import uuid
import time
import hashlib
from typing import Dict, Optional, List
from firebase.client import FirebaseClient
from utils.security import SecurityHelper

class UserService:
    """Service for user management"""
    
    def __init__(self, firebase_client: FirebaseClient):
        self.firebase_client = firebase_client
        self.security_helper = SecurityHelper()
    
    def create_user(self, telegram_id: str, referral_code: str = None) -> Dict:
        """Create a new user"""
        user_id = str(uuid.uuid4())
        current_time = int(time.time())
        
        user_data = {
            'id': user_id,
            'telegramId': telegram_id,
            'balance': 0.0,
            'totalEarned': 0.0,
            'referralCode': self._generate_referral_code(telegram_id),
            'referredBy': referral_code,
            'referralCount': 0,
            'status': 'active',
            'adsWatchedToday': 0,
            'lastAdWatch': 0,
            'withdrawalRequests': 0,
            'createdAt': current_time,
            'updatedAt': current_time,
            'lastActive': current_time
        }
        
        # Save user to Firebase
        self.firebase_client.create_document('users', user_id, user_data)
        
        # Handle referral bonus if referred
        if referral_code:
            self._process_referral_bonus(referral_code, user_id)
        
        # Create user index for quick telegram_id lookup
        self.firebase_client.create_document('user_index', telegram_id, {'userId': user_id})
        
        return user_data
    
    def get_user_by_telegram_id(self, telegram_id: str) -> Optional[Dict]:
        """Get user by Telegram ID"""
        # First check index
        index_doc = self.firebase_client.get_document('user_index', telegram_id)
        if not index_doc:
            return None
        
        user_id = index_doc.get('userId')
        if not user_id:
            return None
        
        return self.firebase_client.get_document('users', user_id)
    
    def get_user_by_id(self, user_id: str) -> Optional[Dict]:
        """Get user by user ID"""
        return self.firebase_client.get_document('users', user_id)
    
    def update_balance(self, user_id: str, amount: float, transaction_type: str) -> bool:
        """Update user balance"""
        try:
            user = self.get_user_by_id(user_id)
            if not user:
                return False
            
            new_balance = user['balance'] + amount
            if new_balance < 0:
                return False  # Insufficient balance
            
            # Update user data
            updates = {
                'balance': new_balance,
                'updatedAt': int(time.time())
            }
            
            if amount > 0:
                updates['totalEarned'] = user['totalEarned'] + amount
            
            self.firebase_client.update_document('users', user_id, updates)
            
            # Create transaction record
            self._create_transaction(user_id, amount, transaction_type)
            
            return True
        
        except Exception as e:
            print(f"Error updating balance: {str(e)}")
            return False
    
    def update_ads_watched(self, telegram_id: str) -> bool:
        """Update daily ads watched count"""
        try:
            user = self.get_user_by_telegram_id(telegram_id)
            if not user:
                return False
            
            current_time = int(time.time())
            last_ad_time = user.get('lastAdWatch', 0)
            
            # Reset daily count if it's a new day
            ads_today = user.get('adsWatchedToday', 0)
            if self._is_new_day(last_ad_time, current_time):
                ads_today = 0
            
            updates = {
                'adsWatchedToday': ads_today + 1,
                'lastAdWatch': current_time,
                'updatedAt': current_time
            }
            
            self.firebase_client.update_document('users', user['id'], updates)
            return True
        
        except Exception as e:
            print(f"Error updating ads watched: {str(e)}")
            return False
    
    def can_watch_ads(self, telegram_id: str, max_ads_per_day: int) -> Dict:
        """Check if user can watch more ads today"""
        user = self.get_user_by_telegram_id(telegram_id)
        if not user:
            return {'can_watch': False, 'reason': 'User not found'}
        
        if user.get('status') != 'active':
            return {'can_watch': False, 'reason': 'Account suspended'}
        
        current_time = int(time.time())
        last_ad_time = user.get('lastAdWatch', 0)
        ads_today = user.get('adsWatchedToday', 0)
        
        # Reset count if new day
        if self._is_new_day(last_ad_time, current_time):
            ads_today = 0
        
        if ads_today >= max_ads_per_day:
            return {
                'can_watch': False,
                'reason': f'Daily limit reached ({max_ads_per_day} ads)',
                'ads_watched_today': ads_today
            }
        
        return {
            'can_watch': True,
            'ads_watched_today': ads_today,
            'remaining_ads': max_ads_per_day - ads_today
        }
    
    def generate_referral_link(self, telegram_id: str) -> str:
        """Generate referral link for user"""
        user = self.get_user_by_telegram_id(telegram_id)
        if not user:
            return None
        
        referral_code = user.get('referralCode')
        bot_username = "your_bot_username"  # Replace with your bot username
        
        return f"https://t.me/{bot_username}?start={referral_code}"
    
    def get_referral_stats(self, telegram_id: str) -> Dict:
        """Get referral statistics for user"""
        user = self.get_user_by_telegram_id(telegram_id)
        if not user:
            return {}
        
        # Query referred users
        referred_users = self.firebase_client.query_collection(
            'users',
            filters={'referredBy': user['referralCode']}
        )
        
        total_referrals = len(referred_users)
        active_referrals = len([u for u in referred_users if u.get('status') == 'active'])
        
        return {
            'referral_code': user['referralCode'],
            'total_referrals': total_referrals,
            'active_referrals': active_referrals,
            'referral_earnings': total_referrals * 0.5  # $0.5 per referral
        }
    
    def ban_user(self, user_id: str, reason: str = None) -> bool:
        """Ban a user"""
        try:
            updates = {
                'status': 'banned',
                'banReason': reason or 'Violation of terms',
                'bannedAt': int(time.time()),
                'updatedAt': int(time.time())
            }
            
            self.firebase_client.update_document('users', user_id, updates)
            return True
        
        except Exception as e:
            print(f"Error banning user: {str(e)}")
            return False
    
    def unban_user(self, user_id: str) -> bool:
        """Unban a user"""
        try:
            updates = {
                'status': 'active',
                'banReason': None,
                'bannedAt': None,
                'updatedAt': int(time.time())
            }
            
            self.firebase_client.update_document('users', user_id, updates)
            return True
        
        except Exception as e:
            print(f"Error unbanning user: {str(e)}")
            return False
    
    def get_user_list(self, limit: int = 50, status: str = None) -> List[Dict]:
        """Get list of users with pagination"""
        users = self.firebase_client.query_collection('users', limit=limit)
        
        if status:
            users = [u for u in users if u.get('status') == status]
        
        return users
    
    def _generate_referral_code(self, telegram_id: str) -> str:
        """Generate unique referral code"""
        hash_input = f"{telegram_id}{int(time.time())}"
        return hashlib.md5(hash_input.encode()).hexdigest()[:8].upper()
    
    def _process_referral_bonus(self, referral_code: str, new_user_id: str) -> None:
        """Process referral bonus for the referrer"""
        try:
            # Find referrer by referral code
            users = self.firebase_client.query_collection('users')
            referrer = None
            
            for user in users:
                if user.get('referralCode') == referral_code:
                    referrer = user
                    break
            
            if referrer:
                # Give bonus to referrer
                bonus_amount = 0.5  # $0.5 referral bonus
                self.update_balance(referrer['id'], bonus_amount, 'referral_bonus')
                
                # Update referral count
                current_count = referrer.get('referralCount', 0)
                self.firebase_client.update_document('users', referrer['id'], {
                    'referralCount': current_count + 1,
                    'updatedAt': int(time.time())
                })
        
        except Exception as e:
            print(f"Error processing referral bonus: {str(e)}")
    
    def _create_transaction(self, user_id: str, amount: float, transaction_type: str) -> None:
        """Create transaction record"""
        transaction_id = str(uuid.uuid4())
        transaction_data = {
            'id': transaction_id,
            'userId': user_id,
            'amount': amount,
            'type': transaction_type,
            'status': 'completed',
            'timestamp': int(time.time())
        }
        
        self.firebase_client.create_document('transactions', transaction_id, transaction_data)
    
    def _is_new_day(self, last_timestamp: int, current_timestamp: int) -> bool:
        """Check if current time is a new day from last timestamp"""
        import datetime
        
        if last_timestamp == 0:
            return True
        
        last_date = datetime.datetime.fromtimestamp(last_timestamp).date()
        current_date = datetime.datetime.fromtimestamp(current_timestamp).date()
        
        return current_date > last_date