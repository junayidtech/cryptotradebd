import uuid
import time
from typing import Dict, List, Optional
from firebase.client import FirebaseClient
from config import Config

class WithdrawalService:
    """Service for withdrawal management"""
    
    def __init__(self, firebase_client: FirebaseClient):
        self.firebase_client = firebase_client
        self.config = Config()
    
    def create_withdrawal_request(self, telegram_id: str, amount: float, method: str, details: dict) -> Dict:
        """Create a new withdrawal request"""
        try:
            # Get user
            from services.user_service import UserService
            user_service = UserService(self.firebase_client)
            user = user_service.get_user_by_telegram_id(telegram_id)
            
            if not user:
                return {'success': False, 'message': 'User not found'}
            
            # Validate amount
            if amount < self.config.MIN_WITHDRAWAL_AMOUNT:
                return {
                    'success': False,
                    'message': f'Minimum withdrawal amount is ${self.config.MIN_WITHDRAWAL_AMOUNT}'
                }
            
            if amount > user['balance']:
                return {'success': False, 'message': 'Insufficient balance'}
            
            # Check withdrawal limits
            withdrawal_check = self._check_withdrawal_limits(user['id'])
            if not withdrawal_check['allowed']:
                return {'success': False, 'message': withdrawal_check['reason']}
            
            # Create withdrawal request
            withdrawal_id = str(uuid.uuid4())
            current_time = int(time.time())
            
            withdrawal_data = {
                'id': withdrawal_id,
                'userId': user['id'],
                'telegramId': telegram_id,
                'amount': amount,
                'method': method,
                'details': details,
                'status': 'pending',
                'requestedAt': current_time,
                'updatedAt': current_time,
                'processedAt': None,
                'processedBy': None,
                'notes': ''
            }
            
            # Save withdrawal request
            self.firebase_client.create_document('withdrawals', withdrawal_id, withdrawal_data)
            
            # Reserve the amount from user balance
            success = user_service.update_balance(user['id'], -amount, 'withdrawal_pending')
            if not success:
                # Cleanup withdrawal request if balance update failed
                self.firebase_client.delete_document('withdrawals', withdrawal_id)
                return {'success': False, 'message': 'Failed to process withdrawal'}
            
            # Update withdrawal request count
            self._update_withdrawal_count(user['id'])
            
            return {
                'success': True,
                'message': 'Withdrawal request submitted successfully',
                'withdrawal_id': withdrawal_id,
                'estimated_processing': '1-3 business days'
            }
        
        except Exception as e:
            print(f"Error creating withdrawal request: {str(e)}")
            return {'success': False, 'message': 'Server error occurred'}
    
    def approve_withdrawal(self, withdrawal_id: str, admin_id: str, notes: str = '') -> Dict:
        """Approve a withdrawal request"""
        try:
            withdrawal = self.firebase_client.get_document('withdrawals', withdrawal_id)
            if not withdrawal:
                return {'success': False, 'message': 'Withdrawal request not found'}
            
            if withdrawal['status'] != 'pending':
                return {'success': False, 'message': f'Withdrawal is already {withdrawal["status"]}'}
            
            current_time = int(time.time())
            
            # Update withdrawal status
            updates = {
                'status': 'approved',
                'processedAt': current_time,
                'processedBy': admin_id,
                'notes': notes,
                'updatedAt': current_time
            }
            
            self.firebase_client.update_document('withdrawals', withdrawal_id, updates)
            
            # Send notification to user
            self._notify_user(withdrawal['telegramId'], 'approved', withdrawal['amount'])
            
            return {'success': True, 'message': 'Withdrawal approved successfully'}
        
        except Exception as e:
            print(f"Error approving withdrawal: {str(e)}")
            return {'success': False, 'message': str(e)}
    
    def reject_withdrawal(self, withdrawal_id: str, admin_id: str, reason: str) -> Dict:
        """Reject a withdrawal request"""
        try:
            withdrawal = self.firebase_client.get_document('withdrawals', withdrawal_id)
            if not withdrawal:
                return {'success': False, 'message': 'Withdrawal request not found'}
            
            if withdrawal['status'] != 'pending':
                return {'success': False, 'message': f'Withdrawal is already {withdrawal["status"]}'}
            
            current_time = int(time.time())
            
            # Update withdrawal status
            updates = {
                'status': 'rejected',
                'processedAt': current_time,
                'processedBy': admin_id,
                'notes': reason,
                'updatedAt': current_time
            }
            
            self.firebase_client.update_document('withdrawals', withdrawal_id, updates)
            
            # Refund the amount to user balance
            from services.user_service import UserService
            user_service = UserService(self.firebase_client)
            user_service.update_balance(withdrawal['userId'], withdrawal['amount'], 'withdrawal_refund')
            
            # Send notification to user
            self._notify_user(withdrawal['telegramId'], 'rejected', withdrawal['amount'], reason)
            
            return {'success': True, 'message': 'Withdrawal rejected and amount refunded'}
        
        except Exception as e:
            print(f"Error rejecting withdrawal: {str(e)}")
            return {'success': False, 'message': str(e)}
    
    def get_withdrawal_requests(self, status: str = None, limit: int = 50) -> List[Dict]:
        """Get withdrawal requests"""
        try:
            withdrawals = self.firebase_client.query_collection('withdrawals', limit=limit)
            
            if status:
                withdrawals = [w for w in withdrawals if w.get('status') == status]
            
            # Sort by request date (newest first)
            withdrawals.sort(key=lambda x: x.get('requestedAt', 0), reverse=True)
            
            return withdrawals
        
        except Exception as e:
            print(f"Error getting withdrawal requests: {str(e)}")
            return []
    
    def get_user_withdrawals(self, telegram_id: str) -> List[Dict]:
        """Get withdrawal history for user"""
        try:
            withdrawals = self.firebase_client.query_collection('withdrawals')
            user_withdrawals = [w for w in withdrawals if w.get('telegramId') == telegram_id]
            
            # Sort by request date (newest first)
            user_withdrawals.sort(key=lambda x: x.get('requestedAt', 0), reverse=True)
            
            return user_withdrawals
        
        except Exception as e:
            print(f"Error getting user withdrawals: {str(e)}")
            return []
    
    def get_withdrawal_stats(self) -> Dict:
        """Get withdrawal statistics"""
        try:
            withdrawals = self.firebase_client.query_collection('withdrawals')
            
            stats = {
                'total_requests': len(withdrawals),
                'pending_requests': len([w for w in withdrawals if w.get('status') == 'pending']),
                'approved_requests': len([w for w in withdrawals if w.get('status') == 'approved']),
                'rejected_requests': len([w for w in withdrawals if w.get('status') == 'rejected']),
                'total_amount_requested': sum(w.get('amount', 0) for w in withdrawals),
                'total_amount_approved': sum(w.get('amount', 0) for w in withdrawals if w.get('status') == 'approved'),
                'pending_amount': sum(w.get('amount', 0) for w in withdrawals if w.get('status') == 'pending')
            }
            
            return stats
        
        except Exception as e:
            print(f"Error getting withdrawal stats: {str(e)}")
            return {}
    
    def _check_withdrawal_limits(self, user_id: str) -> Dict:
        """Check if user can make withdrawal request"""
        try:
            # Get user's recent withdrawals
            current_time = int(time.time())
            one_day_ago = current_time - (24 * 60 * 60)
            one_week_ago = current_time - (7 * 24 * 60 * 60)
            
            withdrawals = self.firebase_client.query_collection('withdrawals')
            user_withdrawals = [w for w in withdrawals if w.get('userId') == user_id]
            
            # Check daily limit (1 withdrawal per day)
            recent_withdrawals = [
                w for w in user_withdrawals
                if w.get('requestedAt', 0) > one_day_ago and w.get('status') != 'rejected'
            ]
            
            if len(recent_withdrawals) >= 1:
                return {
                    'allowed': False,
                    'reason': 'You can only make 1 withdrawal request per day'
                }
            
            # Check weekly limit (3 withdrawals per week)
            weekly_withdrawals = [
                w for w in user_withdrawals
                if w.get('requestedAt', 0) > one_week_ago and w.get('status') != 'rejected'
            ]
            
            if len(weekly_withdrawals) >= 3:
                return {
                    'allowed': False,
                    'reason': 'Weekly withdrawal limit reached (3 per week)'
                }
            
            # Check for pending withdrawals
            pending_withdrawals = [w for w in user_withdrawals if w.get('status') == 'pending']
            if len(pending_withdrawals) > 0:
                return {
                    'allowed': False,
                    'reason': 'You have a pending withdrawal request'
                }
            
            return {'allowed': True}
        
        except Exception as e:
            print(f"Error checking withdrawal limits: {str(e)}")
            return {'allowed': False, 'reason': 'Unable to verify withdrawal limits'}
    
    def _update_withdrawal_count(self, user_id: str) -> None:
        """Update user's withdrawal request count"""
        try:
            user = self.firebase_client.get_document('users', user_id)
            if user:
                current_count = user.get('withdrawalRequests', 0)
                self.firebase_client.update_document('users', user_id, {
                    'withdrawalRequests': current_count + 1,
                    'updatedAt': int(time.time())
                })
        except Exception as e:
            print(f"Error updating withdrawal count: {str(e)}")
    
    def _notify_user(self, telegram_id: str, status: str, amount: float, reason: str = None) -> None:
        """Notify user about withdrawal status change"""
        try:
            from bot.telegram_bot import TelegramBot
            from config import Config
            
            bot = TelegramBot(Config.TELEGRAM_BOT_TOKEN)
            
            if status == 'approved':
                message = f"✅ Your withdrawal request of ${amount:.2f} has been approved and will be processed within 1-3 business days."
            elif status == 'rejected':
                message = f"❌ Your withdrawal request of ${amount:.2f} has been rejected.\nReason: {reason}\n\nThe amount has been refunded to your balance."
            else:
                message = f"ℹ️ Your withdrawal request status has been updated to: {status}"
            
            bot.send_notification(int(telegram_id), message)
        
        except Exception as e:
            print(f"Error notifying user: {str(e)}")