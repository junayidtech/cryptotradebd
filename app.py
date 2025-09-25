from flask import Flask, request, jsonify, render_template, session, redirect, url_for
from flask_cors import CORS
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
import logging
import json

from config import Config
from firebase.client import FirebaseClient
from bot.telegram_bot import TelegramBot
from services.user_service import UserService
from services.ad_service import AdService
from services.withdrawal_service import WithdrawalService
from admin.routes import admin_bp
from utils.security import SecurityHelper
from utils.decorators import require_auth, admin_required

# Initialize Flask app
app = Flask(__name__)
app.config.from_object(Config)
CORS(app)

# Initialize rate limiter
limiter = Limiter(
    app,
    key_func=get_remote_address,
    default_limits=["200 per day", "50 per hour"]
)

# Initialize services
firebase_client = FirebaseClient()
telegram_bot = TelegramBot(app.config['TELEGRAM_BOT_TOKEN'])
user_service = UserService(firebase_client)
ad_service = AdService(firebase_client)
withdrawal_service = WithdrawalService(firebase_client)
security_helper = SecurityHelper()

# Register admin blueprint
app.register_blueprint(admin_bp, url_prefix='/admin')

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/webhook', methods=['POST'])
@limiter.limit("100 per minute")
def webhook():
    """Handle Telegram webhook"""
    try:
        update_data = request.get_json()
        if not update_data:
            return jsonify({'error': 'No data received'}), 400
        
        # Verify webhook secret
        secret_header = request.headers.get('X-Telegram-Bot-Api-Secret-Token')
        if secret_header != app.config['TELEGRAM_WEBHOOK_SECRET']:
            logger.warning("Invalid webhook secret")
            return jsonify({'error': 'Invalid secret'}), 401
        
        # Process update
        result = telegram_bot.process_update(update_data)
        return jsonify({'status': 'ok', 'result': result})
    
    except Exception as e:
        logger.error(f"Webhook error: {str(e)}")
        return jsonify({'error': 'Internal server error'}), 500

@app.route('/miniapp')
def miniapp():
    """Serve Mini App interface"""
    return render_template('miniapp.html')

@app.route('/api/user/register', methods=['POST'])
@limiter.limit("5 per minute")
def register_user():
    """Register a new user"""
    try:
        data = request.get_json()
        telegram_id = data.get('telegram_id')
        referral_code = data.get('referral_code')
        
        if not telegram_id:
            return jsonify({'error': 'Telegram ID required'}), 400
        
        # Check if user already exists
        existing_user = user_service.get_user_by_telegram_id(telegram_id)
        if existing_user:
            return jsonify({'user': existing_user})
        
        # Create new user
        user = user_service.create_user(telegram_id, referral_code)
        return jsonify({'user': user})
    
    except Exception as e:
        logger.error(f"Registration error: {str(e)}")
        return jsonify({'error': 'Registration failed'}), 500

@app.route('/api/user/<telegram_id>')
@limiter.limit("30 per minute")
def get_user(telegram_id):
    """Get user data"""
    try:
        user = user_service.get_user_by_telegram_id(telegram_id)
        if not user:
            return jsonify({'error': 'User not found'}), 404
        return jsonify({'user': user})
    
    except Exception as e:
        logger.error(f"Get user error: {str(e)}")
        return jsonify({'error': 'Failed to get user'}), 500

@app.route('/api/ads/available')
@limiter.limit("60 per hour")
def get_available_ads():
    """Get available ads for user"""
    try:
        telegram_id = request.args.get('telegram_id')
        if not telegram_id:
            return jsonify({'error': 'Telegram ID required'}), 400
        
        ads = ad_service.get_available_ads(telegram_id)
        return jsonify({'ads': ads})
    
    except Exception as e:
        logger.error(f"Get ads error: {str(e)}")
        return jsonify({'error': 'Failed to get ads'}), 500

@app.route('/api/ads/complete', methods=['POST'])
@limiter.limit("100 per day")
def complete_ad():
    """Complete ad viewing and reward user"""
    try:
        data = request.get_json()
        telegram_id = data.get('telegram_id')
        ad_id = data.get('ad_id')
        verification_token = data.get('verification_token')
        
        if not all([telegram_id, ad_id, verification_token]):
            return jsonify({'error': 'Missing required parameters'}), 400
        
        # Verify ad completion
        result = ad_service.complete_ad(telegram_id, ad_id, verification_token)
        if not result['success']:
            return jsonify({'error': result['message']}), 400
        
        return jsonify(result)
    
    except Exception as e:
        logger.error(f"Ad completion error: {str(e)}")
        return jsonify({'error': 'Failed to complete ad'}), 500

@app.route('/api/withdrawal/request', methods=['POST'])
@limiter.limit("3 per hour")
def request_withdrawal():
    """Request withdrawal"""
    try:
        data = request.get_json()
        telegram_id = data.get('telegram_id')
        amount = data.get('amount')
        method = data.get('method')
        details = data.get('details')
        
        if not all([telegram_id, amount, method, details]):
            return jsonify({'error': 'Missing required parameters'}), 400
        
        result = withdrawal_service.create_withdrawal_request(
            telegram_id, amount, method, details
        )
        
        if not result['success']:
            return jsonify({'error': result['message']}), 400
        
        return jsonify(result)
    
    except Exception as e:
        logger.error(f"Withdrawal request error: {str(e)}")
        return jsonify({'error': 'Failed to request withdrawal'}), 500

@app.route('/api/referral/generate', methods=['POST'])
@limiter.limit("10 per hour")
def generate_referral_link():
    """Generate referral link for user"""
    try:
        data = request.get_json()
        telegram_id = data.get('telegram_id')
        
        if not telegram_id:
            return jsonify({'error': 'Telegram ID required'}), 400
        
        referral_link = user_service.generate_referral_link(telegram_id)
        return jsonify({'referral_link': referral_link})
    
    except Exception as e:
        logger.error(f"Referral generation error: {str(e)}")
        return jsonify({'error': 'Failed to generate referral'}), 500

@app.errorhandler(404)
def not_found(error):
    return jsonify({'error': 'Not found'}), 404

@app.errorhandler(500)
def internal_error(error):
    logger.error(f"Internal error: {str(error)}")
    return jsonify({'error': 'Internal server error'}), 500

if __name__ == '__main__':
    app.run(host=Config.HOST, port=Config.PORT, debug=Config.DEBUG)