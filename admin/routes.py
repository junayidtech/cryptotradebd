from flask import Blueprint, render_template, request, jsonify, session, redirect, url_for, flash
from functools import wraps
import time
from config import Config
from firebase.client import FirebaseClient
from services.user_service import UserService
from services.ad_service import AdService
from services.withdrawal_service import WithdrawalService
from bot.telegram_bot import TelegramBot

admin_bp = Blueprint('admin', __name__)

# Initialize services
firebase_client = FirebaseClient()
user_service = UserService(firebase_client)
ad_service = AdService(firebase_client)
withdrawal_service = WithdrawalService(firebase_client)
telegram_bot = TelegramBot(Config.TELEGRAM_BOT_TOKEN)

def admin_required(f):
    """Decorator to require admin authentication"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('admin_logged_in'):
            return redirect(url_for('admin.login'))
        return f(*args, **kwargs)
    return decorated_function

@admin_bp.route('/login', methods=['GET', 'POST'])
def login():
    """Admin login"""
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        if username == Config.ADMIN_USERNAME and password == Config.ADMIN_PASSWORD:
            session['admin_logged_in'] = True
            session['admin_username'] = username
            flash('Login successful!', 'success')
            return redirect(url_for('admin.dashboard'))
        else:
            flash('Invalid credentials!', 'error')
    
    return render_template('admin/login.html')

@admin_bp.route('/logout')
def logout():
    """Admin logout"""
    session.pop('admin_logged_in', None)
    session.pop('admin_username', None)
    flash('Logged out successfully!', 'success')
    return redirect(url_for('admin.login'))

@admin_bp.route('/')
@admin_bp.route('/dashboard')
@admin_required
def dashboard():
    """Admin dashboard"""
    try:
        # Get stats
        users = user_service.get_user_list(limit=100)
        withdrawals = withdrawal_service.get_withdrawal_requests(limit=100)
        withdrawal_stats = withdrawal_service.get_withdrawal_stats()
        ad_stats = ad_service.get_ad_stats()
        
        stats = {
            'total_users': len(users),
            'active_users': len([u for u in users if u.get('status') == 'active']),
            'banned_users': len([u for u in users if u.get('status') == 'banned']),
            'total_earned': sum(u.get('totalEarned', 0) for u in users),
            'total_balance': sum(u.get('balance', 0) for u in users),
            'pending_withdrawals': withdrawal_stats.get('pending_requests', 0),
            'pending_amount': withdrawal_stats.get('pending_amount', 0),
            'total_ads': ad_stats.get('total_ads', 0),
            'active_ads': ad_stats.get('active_ads', 0)
        }
        
        # Recent activity
        recent_users = sorted(users, key=lambda x: x.get('createdAt', 0), reverse=True)[:5]
        recent_withdrawals = sorted(withdrawals, key=lambda x: x.get('requestedAt', 0), reverse=True)[:5]
        
        return render_template('admin/dashboard.html', 
                               stats=stats, 
                               recent_users=recent_users,
                               recent_withdrawals=recent_withdrawals)
    
    except Exception as e:
        flash(f'Error loading dashboard: {str(e)}', 'error')
        return render_template('admin/dashboard.html', stats={}, recent_users=[], recent_withdrawals=[])

@admin_bp.route('/users')
@admin_required
def users():
    """User management"""
    try:
        page = request.args.get('page', 1, type=int)
        status = request.args.get('status', 'all')
        
        users_list = user_service.get_user_list(limit=50)
        
        if status != 'all':
            users_list = [u for u in users_list if u.get('status') == status]
        
        return render_template('admin/users.html', users=users_list, current_status=status)
    
    except Exception as e:
        flash(f'Error loading users: {str(e)}', 'error')
        return render_template('admin/users.html', users=[], current_status='all')

@admin_bp.route('/users/<user_id>/ban', methods=['POST'])
@admin_required
def ban_user(user_id):
    """Ban a user"""
    try:
        reason = request.form.get('reason', 'Terms violation')
        success = user_service.ban_user(user_id, reason)
        
        if success:
            flash('User banned successfully!', 'success')
        else:
            flash('Failed to ban user!', 'error')
    
    except Exception as e:
        flash(f'Error banning user: {str(e)}', 'error')
    
    return redirect(url_for('admin.users'))

@admin_bp.route('/users/<user_id>/unban', methods=['POST'])
@admin_required
def unban_user(user_id):
    """Unban a user"""
    try:
        success = user_service.unban_user(user_id)
        
        if success:
            flash('User unbanned successfully!', 'success')
        else:
            flash('Failed to unban user!', 'error')
    
    except Exception as e:
        flash(f'Error unbanning user: {str(e)}', 'error')
    
    return redirect(url_for('admin.users'))

@admin_bp.route('/withdrawals')
@admin_required
def withdrawals():
    """Withdrawal management"""
    try:
        status = request.args.get('status', 'pending')
        withdrawals_list = withdrawal_service.get_withdrawal_requests(status=status if status != 'all' else None, limit=100)
        
        return render_template('admin/withdrawals.html', 
                               withdrawals=withdrawals_list, 
                               current_status=status)
    
    except Exception as e:
        flash(f'Error loading withdrawals: {str(e)}', 'error')
        return render_template('admin/withdrawals.html', withdrawals=[], current_status='pending')

@admin_bp.route('/withdrawals/<withdrawal_id>/approve', methods=['POST'])
@admin_required
def approve_withdrawal(withdrawal_id):
    """Approve withdrawal"""
    try:
        notes = request.form.get('notes', '')
        admin_id = session.get('admin_username', 'admin')
        
        result = withdrawal_service.approve_withdrawal(withdrawal_id, admin_id, notes)
        
        if result['success']:
            flash('Withdrawal approved successfully!', 'success')
        else:
            flash(f'Failed to approve withdrawal: {result["message"]}', 'error')
    
    except Exception as e:
        flash(f'Error approving withdrawal: {str(e)}', 'error')
    
    return redirect(url_for('admin.withdrawals'))

@admin_bp.route('/withdrawals/<withdrawal_id>/reject', methods=['POST'])
@admin_required
def reject_withdrawal(withdrawal_id):
    """Reject withdrawal"""
    try:
        reason = request.form.get('reason', 'Not specified')
        admin_id = session.get('admin_username', 'admin')
        
        result = withdrawal_service.reject_withdrawal(withdrawal_id, admin_id, reason)
        
        if result['success']:
            flash('Withdrawal rejected successfully!', 'success')
        else:
            flash(f'Failed to reject withdrawal: {result["message"]}', 'error')
    
    except Exception as e:
        flash(f'Error rejecting withdrawal: {str(e)}', 'error')
    
    return redirect(url_for('admin.withdrawals'))

@admin_bp.route('/ads')
@admin_required
def ads():
    """Ad management"""
    try:
        ads_list = ad_service.get_ads_list(limit=50)
        return render_template('admin/ads.html', ads=ads_list)
    
    except Exception as e:
        flash(f'Error loading ads: {str(e)}', 'error')
        return render_template('admin/ads.html', ads=[])

@admin_bp.route('/ads/create', methods=['GET', 'POST'])
@admin_required
def create_ad():
    """Create new ad"""
    if request.method == 'POST':
        try:
            ad_data = {
                'title': request.form.get('title'),
                'description': request.form.get('description'),
                'type': request.form.get('type'),
                'url': request.form.get('url'),
                'reward': float(request.form.get('reward')),
                'duration': int(request.form.get('duration', 30)),
                'active': request.form.get('active') == 'on'
            }
            
            result = ad_service.create_ad(ad_data)
            
            if result['success']:
                flash('Ad created successfully!', 'success')
                return redirect(url_for('admin.ads'))
            else:
                flash(f'Failed to create ad: {result["message"]}', 'error')
        
        except Exception as e:
            flash(f'Error creating ad: {str(e)}', 'error')
    
    return render_template('admin/create_ad.html')

@admin_bp.route('/ads/<ad_id>/toggle', methods=['POST'])
@admin_required
def toggle_ad(ad_id):
    """Toggle ad active status"""
    try:
        ad = firebase_client.get_document('ads', ad_id)
        if ad:
            new_status = not ad.get('active', False)
            success = ad_service.update_ad(ad_id, {'active': new_status})
            
            if success:
                status_text = 'activated' if new_status else 'deactivated'
                flash(f'Ad {status_text} successfully!', 'success')
            else:
                flash('Failed to update ad!', 'error')
        else:
            flash('Ad not found!', 'error')
    
    except Exception as e:
        flash(f'Error updating ad: {str(e)}', 'error')
    
    return redirect(url_for('admin.ads'))

@admin_bp.route('/broadcast', methods=['GET', 'POST'])
@admin_required
def broadcast():
    """Broadcast message to users"""
    if request.method == 'POST':
        try:
            message = request.form.get('message')
            target = request.form.get('target', 'all')
            
            # Get target users
            users = user_service.get_user_list(limit=1000)
            
            if target == 'active':
                users = [u for u in users if u.get('status') == 'active']
            elif target == 'banned':
                users = [u for u in users if u.get('status') == 'banned']
            
            user_ids = [int(u['telegramId']) for u in users if u.get('telegramId')]
            
            if user_ids:
                result = telegram_bot.broadcast_message(user_ids, message)
                flash(f'Message broadcast to {len(user_ids)} users!', 'success')
            else:
                flash('No users found to broadcast to!', 'warning')
        
        except Exception as e:
            flash(f'Error broadcasting message: {str(e)}', 'error')
    
    return render_template('admin/broadcast.html')

@admin_bp.route('/api/stats')
@admin_required
def api_stats():
    """API endpoint for dashboard stats"""
    try:
        users = user_service.get_user_list(limit=1000)
        withdrawal_stats = withdrawal_service.get_withdrawal_stats()
        ad_stats = ad_service.get_ad_stats()
        
        stats = {
            'users': {
                'total': len(users),
                'active': len([u for u in users if u.get('status') == 'active']),
                'banned': len([u for u in users if u.get('status') == 'banned'])
            },
            'earnings': {
                'total_earned': sum(u.get('totalEarned', 0) for u in users),
                'total_balance': sum(u.get('balance', 0) for u in users)
            },
            'withdrawals': withdrawal_stats,
            'ads': ad_stats
        }
        
        return jsonify(stats)
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500