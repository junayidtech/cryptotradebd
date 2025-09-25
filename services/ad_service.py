import uuid
import time
import hashlib
from typing import Dict, List, Optional
from firebase.client import FirebaseClient
from config import Config

class AdService:
    """Service for ad management"""
    
    def __init__(self, firebase_client: FirebaseClient):
        self.firebase_client = firebase_client
        self.config = Config()
    
    def get_available_ads(self, telegram_id: str) -> List[Dict]:
        """Get available ads for user"""
        try:
            # Check if user can watch more ads
            from services.user_service import UserService
            user_service = UserService(self.firebase_client)
            
            can_watch = user_service.can_watch_ads(telegram_id, self.config.MAX_ADS_PER_DAY)
            if not can_watch['can_watch']:
                return []
            
            # Get active ads
            ads = self.firebase_client.query_collection('ads')
            active_ads = [ad for ad in ads if ad.get('active', False)]
            
            # Add verification tokens
            for ad in active_ads:
                ad['verification_token'] = self._generate_verification_token(telegram_id, ad['id'])
            
            return active_ads
        
        except Exception as e:
            print(f"Error getting available ads: {str(e)}")
            return []
    
    def complete_ad(self, telegram_id: str, ad_id: str, verification_token: str) -> Dict:
        """Complete ad viewing and reward user"""
        try:
            # Verify the token
            expected_token = self._generate_verification_token(telegram_id, ad_id)
            if verification_token != expected_token:
                return {'success': False, 'message': 'Invalid verification token'}
            
            # Check if user can watch ads
            from services.user_service import UserService
            user_service = UserService(self.firebase_client)
            
            can_watch = user_service.can_watch_ads(telegram_id, self.config.MAX_ADS_PER_DAY)
            if not can_watch['can_watch']:
                return {'success': False, 'message': can_watch['reason']}
            
            # Get ad details
            ad = self.firebase_client.get_document('ads', ad_id)
            if not ad or not ad.get('active', False):
                return {'success': False, 'message': 'Ad not available'}
            
            # Get user
            user = user_service.get_user_by_telegram_id(telegram_id)
            if not user:
                return {'success': False, 'message': 'User not found'}
            
            # Check rate limiting (prevent spam)
            current_time = int(time.time())
            last_ad_time = user.get('lastAdWatch', 0)
            if current_time - last_ad_time < 30:  # 30 seconds between ads
                return {'success': False, 'message': 'Please wait before watching another ad'}
            
            # Award the user
            reward_amount = ad.get('reward', 0.01)  # Default $0.01
            success = user_service.update_balance(user['id'], reward_amount, 'ad_reward')
            
            if not success:
                return {'success': False, 'message': 'Failed to update balance'}
            
            # Update ads watched count
            user_service.update_ads_watched(telegram_id)
            
            # Update ad impressions
            self._update_ad_impressions(ad_id)
            
            return {
                'success': True,
                'message': f'Ad completed! You earned ${reward_amount:.2f}',
                'reward_amount': reward_amount,
                'new_balance': user['balance'] + reward_amount
            }
        
        except Exception as e:
            print(f"Error completing ad: {str(e)}")
            return {'success': False, 'message': 'Server error occurred'}
    
    def create_ad(self, ad_data: Dict) -> Dict:
        """Create a new ad"""
        try:
            ad_id = str(uuid.uuid4())
            current_time = int(time.time())
            
            ad_data.update({
                'id': ad_id,
                'impressions': 0,
                'completions': 0,
                'createdAt': current_time,
                'updatedAt': current_time
            })
            
            self.firebase_client.create_document('ads', ad_id, ad_data)
            return {'success': True, 'ad_id': ad_id}
        
        except Exception as e:
            print(f"Error creating ad: {str(e)}")
            return {'success': False, 'message': str(e)}
    
    def update_ad(self, ad_id: str, updates: Dict) -> bool:
        """Update an ad"""
        try:
            updates['updatedAt'] = int(time.time())
            self.firebase_client.update_document('ads', ad_id, updates)
            return True
        
        except Exception as e:
            print(f"Error updating ad: {str(e)}")
            return False
    
    def delete_ad(self, ad_id: str) -> bool:
        """Delete an ad"""
        try:
            return self.firebase_client.delete_document('ads', ad_id)
        except Exception as e:
            print(f"Error deleting ad: {str(e)}")
            return False
    
    def get_ad_stats(self, ad_id: str = None) -> Dict:
        """Get ad statistics"""
        try:
            if ad_id:
                # Get specific ad stats
                ad = self.firebase_client.get_document('ads', ad_id)
                if not ad:
                    return {}
                
                return {
                    'id': ad_id,
                    'title': ad.get('title', 'Unknown'),
                    'impressions': ad.get('impressions', 0),
                    'completions': ad.get('completions', 0),
                    'completion_rate': self._calculate_completion_rate(ad.get('impressions', 0), ad.get('completions', 0)),
                    'reward': ad.get('reward', 0),
                    'status': 'Active' if ad.get('active', False) else 'Inactive'
                }
            else:
                # Get overall stats
                ads = self.firebase_client.query_collection('ads')
                total_ads = len(ads)
                active_ads = len([ad for ad in ads if ad.get('active', False)])
                total_impressions = sum(ad.get('impressions', 0) for ad in ads)
                total_completions = sum(ad.get('completions', 0) for ad in ads)
                
                return {
                    'total_ads': total_ads,
                    'active_ads': active_ads,
                    'total_impressions': total_impressions,
                    'total_completions': total_completions,
                    'average_completion_rate': self._calculate_completion_rate(total_impressions, total_completions)
                }
        
        except Exception as e:
            print(f"Error getting ad stats: {str(e)}")
            return {}
    
    def get_ads_list(self, limit: int = 50) -> List[Dict]:
        """Get list of ads"""
        try:
            ads = self.firebase_client.query_collection('ads', limit=limit)
            
            # Add calculated fields
            for ad in ads:
                ad['completion_rate'] = self._calculate_completion_rate(
                    ad.get('impressions', 0),
                    ad.get('completions', 0)
                )
                ad['status_text'] = 'Active' if ad.get('active', False) else 'Inactive'
            
            return ads
        
        except Exception as e:
            print(f"Error getting ads list: {str(e)}")
            return []
    
    def _generate_verification_token(self, telegram_id: str, ad_id: str) -> str:
        """Generate verification token for ad completion"""
        current_minute = int(time.time() // 60)  # Changes every minute
        data = f"{telegram_id}:{ad_id}:{current_minute}:secret_salt"
        return hashlib.sha256(data.encode()).hexdigest()[:16]
    
    def _update_ad_impressions(self, ad_id: str) -> None:
        """Update ad impression count"""
        try:
            ad = self.firebase_client.get_document('ads', ad_id)
            if ad:
                new_completions = ad.get('completions', 0) + 1
                self.firebase_client.update_document('ads', ad_id, {
                    'completions': new_completions,
                    'updatedAt': int(time.time())
                })
        except Exception as e:
            print(f"Error updating ad impressions: {str(e)}")
    
    def _calculate_completion_rate(self, impressions: int, completions: int) -> float:
        """Calculate completion rate percentage"""
        if impressions == 0:
            return 0.0
        return round((completions / impressions) * 100, 2)
    
    def seed_demo_ads(self) -> None:
        """Seed some demo ads for testing"""
        demo_ads = [
            {
                'title': 'Watch and Earn - Gaming App',
                'description': 'Watch this 30-second video about a new gaming app',
                'type': 'video',
                'duration': 30,
                'reward': 0.05,
                'active': True,
                'url': 'https://example.com/ad1'
            },
            {
                'title': 'Survey - Shopping Habits',
                'description': 'Quick 2-minute survey about your shopping preferences',
                'type': 'survey',
                'duration': 120,
                'reward': 0.15,
                'active': True,
                'url': 'https://example.com/survey1'
            },
            {
                'title': 'App Install - Photo Editor',
                'description': 'Install and try this photo editing app for 5 minutes',
                'type': 'install',
                'duration': 300,
                'reward': 0.25,
                'active': True,
                'url': 'https://example.com/install1'
            }
        ]
        
        for ad_data in demo_ads:
            self.create_ad(ad_data)