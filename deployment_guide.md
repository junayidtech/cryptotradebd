# Telegram Mini App Bot Deployment Guide

## Prerequisites

1. **Python 3.8+** installed
2. **Firebase Project** set up
3. **Telegram Bot Token** from @BotFather
4. **Domain/Server** for hosting (VPS, Heroku, etc.)
5. **Redis** server (for rate limiting)

## Firebase Setup

### 1. Create Firebase Project
```bash
# Go to https://console.firebase.google.com
# Create a new project
# Enable Firestore Database
# Get your project credentials
```

### 2. Configure Firestore Rules
```bash
# Copy the rules from firebase-rules.json to your Firestore Rules
```

### 3. Get Firebase Configuration
```bash
# Go to Project Settings > Service Accounts
# Generate new private key
# Note your project ID and database URL
```

## Telegram Bot Setup

### 1. Create Bot with BotFather
```bash
# Message @BotFather on Telegram
/newbot
# Follow instructions to create bot
# Get your bot token
```

### 2. Set Bot Commands
```bash
# Message @BotFather
/setcommands
# Set these commands:
start - Register or login
dashboard - Open Mini App
balance - Check balance
help - Show help
```

### 3. Configure Mini App (Optional)
```bash
# Message @BotFather
/newapp
# Follow instructions to set up Mini App
# Use your domain/miniapp as the URL
```

## Local Development Setup

### 1. Clone and Install Dependencies
```bash
git clone <your-repository>
cd telegram-ads-bot
pip install -r requirements.txt
```

### 2. Environment Configuration
```bash
cp .env.example .env
# Edit .env with your configuration:

FLASK_DEBUG=True
SECRET_KEY=your-super-secret-key
TELEGRAM_BOT_TOKEN=1234567890:ABC123...
TELEGRAM_WEBHOOK_URL=https://your-domain.com/webhook
TELEGRAM_WEBHOOK_SECRET=your-webhook-secret
FIREBASE_PROJECT_ID=your-project-id
FIREBASE_API_KEY=your-api-key
FIREBASE_DATABASE_URL=https://your-project.firebaseio.com
ADMIN_USERNAME=admin
ADMIN_PASSWORD=secure-admin-password
```

### 3. Initialize Database (Demo Data)
```python
# Run this script to create demo ads
python -c "
from services.ad_service import AdService
from firebase.client import FirebaseClient
firebase_client = FirebaseClient()
ad_service = AdService(firebase_client)
ad_service.seed_demo_ads()
print('Demo ads created successfully!')
"
```

### 4. Run Development Server
```bash
python app.py
# Server will run on http://localhost:5000
```

## Production Deployment

### Option 1: VPS Deployment (Ubuntu)

#### 1. Server Setup
```bash
# Update system
sudo apt update && sudo apt upgrade -y

# Install Python and dependencies
sudo apt install python3 python3-pip python3-venv nginx redis-server -y

# Clone your repository
git clone <your-repository>
cd telegram-ads-bot
```

#### 2. Python Environment
```bash
# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
pip install gunicorn
```

#### 3. Environment Configuration
```bash
# Create production .env file
nano .env
# Add your production configuration
```

#### 4. Nginx Configuration
```bash
# Create Nginx config
sudo nano /etc/nginx/sites-available/adsbot

# Add this configuration:
server {
    listen 80;
    server_name your-domain.com;

    location / {
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}

# Enable site
sudo ln -s /etc/nginx/sites-available/adsbot /etc/nginx/sites-enabled
sudo nginx -t
sudo systemctl restart nginx
```

#### 5. SSL Certificate (Let's Encrypt)
```bash
sudo apt install certbot python3-certbot-nginx -y
sudo certbot --nginx -d your-domain.com
```

#### 6. Systemd Service
```bash
# Create service file
sudo nano /etc/systemd/system/adsbot.service

# Add configuration:
[Unit]
Description=AdsBot Telegram Mini App
After=network.target

[Service]
User=ubuntu
Group=ubuntu
WorkingDirectory=/home/ubuntu/telegram-ads-bot
Environment=PATH=/home/ubuntu/telegram-ads-bot/venv/bin
ExecStart=/home/ubuntu/telegram-ads-bot/venv/bin/gunicorn --workers 3 --bind 127.0.0.1:5000 app:app
Restart=always

[Install]
WantedBy=multi-user.target

# Enable and start service
sudo systemctl daemon-reload
sudo systemctl enable adsbot
sudo systemctl start adsbot
```

### Option 2: Heroku Deployment

#### 1. Heroku Setup
```bash
# Install Heroku CLI
# Login to Heroku
heroku login

# Create app
heroku create your-app-name
```

#### 2. Add Required Files
```bash
# Create Procfile
echo "web: gunicorn app:app" > Procfile

# Create runtime.txt
echo "python-3.9.16" > runtime.txt
```

#### 3. Configure Environment Variables
```bash
heroku config:set FLASK_DEBUG=False
heroku config:set SECRET_KEY=your-secret-key
heroku config:set TELEGRAM_BOT_TOKEN=your-bot-token
heroku config:set TELEGRAM_WEBHOOK_URL=https://your-app.herokuapp.com/webhook
heroku config:set FIREBASE_PROJECT_ID=your-project-id
heroku config:set FIREBASE_API_KEY=your-api-key
# ... add all other environment variables
```

#### 4. Deploy
```bash
git add .
git commit -m "Initial deployment"
git push heroku main
```

### Option 3: Termux (Android) Deployment

#### 1. Install Termux
```bash
# Install Termux from F-Droid or Google Play
# Update packages
pkg update && pkg upgrade
```

#### 2. Install Dependencies
```bash
pkg install python git redis
pip install --upgrade pip
```

#### 3. Setup Application
```bash
git clone <your-repository>
cd telegram-ads-bot
pip install -r requirements.txt
```

#### 4. Configure Environment
```bash
cp .env.example .env
nano .env  # Edit with your configuration
```

#### 5. Run Application
```bash
# Start Redis
redis-server &

# Run application
python app.py
```

## Telegram Webhook Setup

### Set Webhook
```bash
# Replace with your bot token and domain
curl -X POST "https://api.telegram.org/bot<YOUR_BOT_TOKEN>/setWebhook" \
     -H "Content-Type: application/json" \
     -d '{
       "url": "https://your-domain.com/webhook",
       "secret_token": "your-webhook-secret"
     }'
```

### Verify Webhook
```bash
curl "https://api.telegram.org/bot<YOUR_BOT_TOKEN>/getWebhookInfo"
```

## Testing

### 1. Test Bot Commands
```bash
# Start your bot on Telegram
/start
/dashboard
/balance
```

### 2. Test API Endpoints
```bash
# Test user registration
curl -X POST http://your-domain.com/api/user/register \
     -H "Content-Type: application/json" \
     -d '{"telegram_id": "123456789"}'

# Test available ads
curl "http://your-domain.com/api/ads/available?telegram_id=123456789"
```

### 3. Test Admin Panel
```bash
# Access admin panel
# Go to http://your-domain.com/admin
# Login with your admin credentials
```

## Monitoring and Maintenance

### 1. Log Monitoring
```bash
# View application logs
sudo journalctl -u adsbot -f

# View Nginx logs
sudo tail -f /var/log/nginx/access.log
sudo tail -f /var/log/nginx/error.log
```

### 2. Database Backup
```bash
# Firestore automatically backs up data
# You can also export data via Firebase Console
```

### 3. Updates
```bash
# Pull latest code
git pull origin main

# Install new dependencies
pip install -r requirements.txt

# Restart service
sudo systemctl restart adsbot
```

## Security Considerations

1. **Environment Variables**: Never commit `.env` file
2. **HTTPS**: Always use SSL in production
3. **Firewall**: Configure firewall to block unnecessary ports
4. **Regular Updates**: Keep system and dependencies updated
5. **Rate Limiting**: Configure Redis for rate limiting
6. **Input Validation**: Validate all user inputs
7. **Authentication**: Use strong admin passwords
8. **Webhook Secret**: Always validate webhook secret

## Troubleshooting

### Common Issues

1. **Webhook Not Working**
   ```bash
   # Check webhook status
   curl "https://api.telegram.org/bot<TOKEN>/getWebhookInfo"
   
   # Delete and reset webhook
   curl -X POST "https://api.telegram.org/bot<TOKEN>/deleteWebhook"
   ```

2. **Firebase Connection Issues**
   ```bash
   # Verify Firebase credentials
   # Check project ID and API key
   # Ensure Firestore is enabled
   ```

3. **Permission Errors**
   ```bash
   # Check file permissions
   chmod +x app.py
   
   # Check service user permissions
   sudo chown -R ubuntu:ubuntu /path/to/app
   ```

4. **Port Issues**
   ```bash
   # Check what's running on port
   sudo netstat -tulnp | grep :5000
   
   # Kill process if needed
   sudo kill -9 <PID>
   ```

## Performance Optimization

1. **Use Redis for caching**
2. **Configure Gunicorn workers based on CPU cores**
3. **Enable Nginx gzip compression**
4. **Implement proper error handling**
5. **Use connection pooling for database**
6. **Monitor application performance**

This completes the comprehensive deployment guide for your Telegram Mini App Bot.