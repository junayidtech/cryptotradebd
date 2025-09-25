import hashlib
import hmac
import time
import re
from typing import Dict, Optional
from urllib.parse import parse_qs

class SecurityHelper:
    """Security utility functions"""
    
    def __init__(self):
        self.suspicious_patterns = [
            r'bot|crawler|spider',  # Bot detection
            r'injection|script|alert',  # Basic XSS detection
            r'union|select|drop|delete',  # SQL injection patterns
        ]
    
    def validate_telegram_data(self, data: Dict, bot_token: str) -> bool:
        """Validate Telegram Mini App init data"""
        try:
            # Extract hash from data
            received_hash = data.pop('hash', None)
            if not received_hash:
                return False
            
            # Create data string for verification
            sorted_data = sorted([f"{k}={v}" for k, v in data.items()])
            data_string = '\n'.join(sorted_data)
            
            # Create secret key
            secret_key = hmac.new(b'WebAppData', bot_token.encode(), hashlib.sha256).digest()
            
            # Calculate expected hash
            expected_hash = hmac.new(secret_key, data_string.encode(), hashlib.sha256).hexdigest()
            
            return hmac.compare_digest(received_hash, expected_hash)
        
        except Exception:
            return False
    
    def generate_device_fingerprint(self, request) -> str:
        """Generate device fingerprint from request"""
        components = [
            request.remote_addr,
            request.headers.get('User-Agent', ''),
            request.headers.get('Accept-Language', ''),
            request.headers.get('Accept-Encoding', '')
        ]
        
        fingerprint_data = '|'.join(components)
        return hashlib.sha256(fingerprint_data.encode()).hexdigest()[:16]
    
    def detect_suspicious_activity(self, user_data: Dict, request_data: Dict) -> Dict:
        """Detect suspicious user activity"""
        flags = []
        risk_score = 0
        
        # Check for excessive ad watching
        ads_today = user_data.get('adsWatchedToday', 0)
        if ads_today > 30:  # More than 30 ads per day
            flags.append('excessive_ad_watching')
            risk_score += 30
        
        # Check for rapid balance accumulation
        total_earned = user_data.get('totalEarned', 0)
        account_age_days = (time.time() - user_data.get('createdAt', time.time())) / 86400
        if account_age_days > 0 and (total_earned / account_age_days) > 10:  # More than $10/day average
            flags.append('rapid_earning')
            risk_score += 25
        
        # Check for multiple withdrawal attempts
        withdrawal_count = user_data.get('withdrawalRequests', 0)
        if withdrawal_count > 5:
            flags.append('excessive_withdrawals')
            risk_score += 20
        
        # Check User-Agent patterns
        user_agent = request_data.get('user_agent', '')
        for pattern in self.suspicious_patterns:
            if re.search(pattern, user_agent, re.IGNORECASE):
                flags.append('suspicious_user_agent')
                risk_score += 40
                break
        
        # Check for same IP multiple accounts
        ip_address = request_data.get('ip_address', '')
        if ip_address and self._check_ip_reuse(ip_address, user_data.get('telegramId')):
            flags.append('ip_reuse')
            risk_score += 35
        
        return {
            'risk_score': min(risk_score, 100),  # Cap at 100
            'flags': flags,
            'is_suspicious': risk_score >= 50,
            'requires_manual_review': risk_score >= 75
        }
    
    def validate_withdrawal_details(self, method: str, details: Dict) -> Dict:
        """Validate withdrawal details"""
        errors = []
        
        if method == 'paypal':
            email = details.get('email', '')
            if not self._validate_email(email):
                errors.append('Invalid PayPal email address')
        
        elif method == 'crypto':
            address = details.get('address', '')
            crypto_type = details.get('type', '').upper()
            if not self._validate_crypto_address(address, crypto_type):
                errors.append(f'Invalid {crypto_type} address')
        
        elif method == 'bank':
            required_fields = ['account_number', 'routing_number', 'bank_name']
            for field in required_fields:
                if not details.get(field):
                    errors.append(f'Missing {field.replace("_", " ").title()}')
        
        else:
            errors.append('Unsupported withdrawal method')
        
        return {
            'valid': len(errors) == 0,
            'errors': errors
        }
    
    def _validate_email(self, email: str) -> bool:
        """Validate email format"""
        pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        return bool(re.match(pattern, email))
    
    def _validate_crypto_address(self, address: str, crypto_type: str) -> bool:
        """Basic crypto address validation"""
        if crypto_type == 'BTC':
            return bool(re.match(r'^[13][a-km-zA-HJ-NP-Z1-9]{25,34}$|^bc1[a-z0-9]{39,59}$', address))
        elif crypto_type == 'ETH':
            return bool(re.match(r'^0x[a-fA-F0-9]{40}$', address))
        elif crypto_type == 'USDT':
            return bool(re.match(r'^T[A-Za-z1-9]{33}$', address))
        return False
    
    def _check_ip_reuse(self, ip_address: str, current_telegram_id: str) -> bool:
        """Check if IP is used by multiple accounts (simplified)"""
        # In a real implementation, you would check your database
        # for other users with the same IP address
        # This is a placeholder that always returns False
        return False
    
    def rate_limit_key(self, identifier: str, action: str) -> str:
        """Generate rate limiting key"""
        return f"rate_limit:{action}:{identifier}"
    
    def hash_sensitive_data(self, data: str) -> str:
        """Hash sensitive data for storage"""
        return hashlib.sha256(data.encode()).hexdigest()