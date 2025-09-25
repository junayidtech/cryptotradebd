import json
import logging
from typing import Dict, Any
import requests
from urllib.parse import urlencode

logger = logging.getLogger(__name__)

class TelegramBot:
    """Telegram Bot API client"""
    
    def __init__(self, token: str):
        self.token = token
        self.base_url = f"https://api.telegram.org/bot{token}"
        
    def process_update(self, update_data: dict) -> dict:
        """Process incoming Telegram update"""
        try:
            if 'message' in update_data:
                return self._handle_message(update_data['message'])
            elif 'callback_query' in update_data:
                return self._handle_callback_query(update_data['callback_query'])
            else:
                return {'status': 'ignored'}
        except Exception as e:
            logger.error(f"Error processing update: {str(e)}")
            return {'status': 'error', 'message': str(e)}
    
    def _handle_message(self, message: dict) -> dict:
        """Handle incoming message"""
        chat_id = message['chat']['id']
        user_id = message['from']['id']
        text = message.get('text', '')
        
        if text.startswith('/start'):
            return self._handle_start_command(chat_id, user_id, text)
        elif text == '/dashboard':
            return self._handle_dashboard_command(chat_id, user_id)
        elif text == '/help':
            return self._handle_help_command(chat_id)
        elif text == '/balance':
            return self._handle_balance_command(chat_id, user_id)
        else:
            return self._send_unknown_command(chat_id)
    
    def _handle_start_command(self, chat_id: int, user_id: int, text: str) -> dict:
        """Handle /start command"""
        # Extract referral code if present
        referral_code = None
        if ' ' in text:
            referral_code = text.split(' ')[1]
        
        # Register user (this would integrate with your user service)
        from services.user_service import UserService
        from firebase.client import FirebaseClient
        
        firebase_client = FirebaseClient()
        user_service = UserService(firebase_client)
        
        try:
            user = user_service.get_user_by_telegram_id(str(user_id))
            if not user:
                user = user_service.create_user(str(user_id), referral_code)
                welcome_text = f"""
🎉 Welcome to AdsPlay Bot!

You've been registered successfully!
💰 Current Balance: ${user['balance']:.2f}

🚀 Start earning by watching ads!
👥 Invite friends and earn ${user_service.firebase_client._from_firestore_format({'referral_bonus': {'doubleValue': 0.5}})['referral_bonus']:.2f} per referral!

Use /dashboard to access your Mini App!
                """
            else:
                welcome_text = f"""
👋 Welcome back!

💰 Current Balance: ${user['balance']:.2f}
📊 Total Earned: ${user['totalEarned']:.2f}

Use /dashboard to access your Mini App!
                """
            
            return self.send_message(chat_id, welcome_text, self._get_main_keyboard())
        
        except Exception as e:
            logger.error(f"Error in start command: {str(e)}")
            return self.send_message(chat_id, "❌ Registration failed. Please try again later.")
    
    def _handle_dashboard_command(self, chat_id: int, user_id: int) -> dict:
        """Handle /dashboard command"""
        keyboard = {
            'inline_keyboard': [[
                {
                    'text': '🚀 Open Mini App',
                    'web_app': {'url': f'https://your-domain.com/miniapp?user_id={user_id}'}
                }
            ]]
        }
        
        return self.send_message(
            chat_id,
            "🎮 Click the button below to open your dashboard:",
            keyboard
        )
    
    def _handle_help_command(self, chat_id: int) -> dict:
        """Handle /help command"""
        help_text = """
🤖 AdsPlay Bot Commands:

/start - Register or login
/dashboard - Open Mini App
/balance - Check your balance
/help - Show this help message

💡 How to earn:
1. Watch ads to earn money
2. Complete daily tasks
3. Invite friends for bonus rewards
4. Withdraw your earnings

📞 Need help? Contact @admin
        """
        return self.send_message(chat_id, help_text)
    
    def _handle_balance_command(self, chat_id: int, user_id: int) -> dict:
        """Handle /balance command"""
        try:
            from services.user_service import UserService
            from firebase.client import FirebaseClient
            
            firebase_client = FirebaseClient()
            user_service = UserService(firebase_client)
            
            user = user_service.get_user_by_telegram_id(str(user_id))
            if not user:
                return self.send_message(chat_id, "❌ User not found. Please use /start to register.")
            
            balance_text = f"""
💰 Your Balance Information:

Current Balance: ${user['balance']:.2f}
Total Earned: ${user['totalEarned']:.2f}
Referrals: {user.get('referralCount', 0)}

Use /dashboard to earn more!
            """
            return self.send_message(chat_id, balance_text)
        
        except Exception as e:
            logger.error(f"Error in balance command: {str(e)}")
            return self.send_message(chat_id, "❌ Failed to get balance. Please try again.")
    
    def _send_unknown_command(self, chat_id: int) -> dict:
        """Send unknown command response"""
        return self.send_message(
            chat_id,
            "❓ Unknown command. Use /help to see available commands."
        )
    
    def _handle_callback_query(self, callback_query: dict) -> dict:
        """Handle callback query"""
        query_id = callback_query['id']
        data = callback_query.get('data', '')
        user_id = callback_query['from']['id']
        
        # Answer the callback query
        self.answer_callback_query(query_id, "Processing...")
        
        return {'status': 'callback_handled', 'data': data}
    
    def send_message(self, chat_id: int, text: str, reply_markup: dict = None) -> dict:
        """Send message to Telegram"""
        url = f"{self.base_url}/sendMessage"
        data = {
            'chat_id': chat_id,
            'text': text,
            'parse_mode': 'HTML'
        }
        
        if reply_markup:
            data['reply_markup'] = json.dumps(reply_markup)
        
        try:
            response = requests.post(url, json=data, timeout=30)
            return response.json()
        except Exception as e:
            logger.error(f"Error sending message: {str(e)}")
            return {'ok': False, 'error': str(e)}
    
    def answer_callback_query(self, callback_query_id: str, text: str = None) -> dict:
        """Answer callback query"""
        url = f"{self.base_url}/answerCallbackQuery"
        data = {'callback_query_id': callback_query_id}
        
        if text:
            data['text'] = text
        
        try:
            response = requests.post(url, json=data, timeout=30)
            return response.json()
        except Exception as e:
            logger.error(f"Error answering callback query: {str(e)}")
            return {'ok': False, 'error': str(e)}
    
    def _get_main_keyboard(self) -> dict:
        """Get main keyboard markup"""
        return {
            'keyboard': [
                [{'text': '🎮 Dashboard'}, {'text': '💰 Balance'}],
                [{'text': '👥 Referrals'}, {'text': '❓ Help'}]
            ],
            'resize_keyboard': True,
            'one_time_keyboard': False
        }
    
    def send_notification(self, user_id: int, message: str) -> dict:
        """Send notification to user"""
        return self.send_message(user_id, f"🔔 {message}")
    
    def broadcast_message(self, user_ids: list, message: str) -> dict:
        """Broadcast message to multiple users"""
        results = []
        for user_id in user_ids:
            result = self.send_message(user_id, message)
            results.append({'user_id': user_id, 'result': result})
        return {'broadcast_results': results}