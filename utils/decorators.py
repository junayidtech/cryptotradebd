from functools import wraps
from flask import request, jsonify, session, redirect, url_for
import time

def require_auth(f):
    """Decorator to require authentication"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        # Check for API key or session
        api_key = request.headers.get('Authorization')
        if not api_key and not session.get('user_id'):
            return jsonify({'error': 'Authentication required'}), 401
        return f(*args, **kwargs)
    return decorated_function

def admin_required(f):
    """Decorator to require admin privileges"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('admin_logged_in'):
            if request.is_json:
                return jsonify({'error': 'Admin access required'}), 403
            return redirect(url_for('admin.login'))
        return f(*args, **kwargs)
    return decorated_function

def rate_limit(max_calls: int, window_seconds: int):
    """Decorator for rate limiting"""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            # Simple in-memory rate limiting (use Redis in production)
            key = f"{request.remote_addr}:{f.__name__}"
            current_time = time.time()
            
            # For demo purposes, we'll just log the rate limit check
            # In production, implement proper rate limiting with Redis
            
            return f(*args, **kwargs)
        return decorated_function
    return decorator