import os
import cv2
import datetime
import logging
import requests
import json
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Setup standard logger
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Import winsound on Windows for audio alerts
import platform
if platform.system() == "Windows":
    import winsound
else:
    winsound = None

class AlertEngine:
    def __init__(self, config):
        """
        config: Dict representing the alert section of config.yaml
        """
        self.enable_sound = config.get('enable_sound', True)
        self.enable_email = config.get('enable_email', False)
        self.enable_slack = config.get('enable_slack', False)
        
        # Load credentials with environment variable priority
        self.email_recipient = os.getenv('EMAIL_RECIPIENT', config.get('email_recipient', ''))
        self.slack_webhook_url = os.getenv('SLACK_WEBHOOK_URL', config.get('slack_webhook_url', ''))
        
        # SMTP Server configurations
        self.smtp_server = os.getenv('SMTP_SERVER', 'smtp.gmail.com')
        self.smtp_port = int(os.getenv('SMTP_PORT', '587'))
        self.smtp_user = os.getenv('SMTP_USER', '')
        self.smtp_password = os.getenv('SMTP_PASSWORD', '')
        self.smtp_from = os.getenv('SMTP_FROM', 'safety-system@construction.com')
        
        # Ensure directories exist
        self.screenshots_dir = "screenshots"
        os.makedirs(self.screenshots_dir, exist_ok=True)

    def trigger_beep(self):
        """Triggers an audible beep alert."""
        if not self.enable_sound:
            return
            
        try:
            if winsound is not None:
                # Beep at 2000 Hz for 150 ms
                winsound.Beep(2000, 150)
            else:
                # Unix terminal bell fallback
                print("\a", end="", flush=True)
        except Exception as e:
            logger.warning(f"Failed to play beep sound: {e}")

    def save_violation_screenshot(self, frame, worker_id, violation_type, camera_id):
        """
        Saves an annotated frame as a screenshot.
        Returns: Relative path to saved image.
        """
        today = datetime.datetime.now().strftime("%Y-%m-%d")
        date_dir = os.path.join(self.screenshots_dir, today)
        os.makedirs(date_dir, exist_ok=True)
        
        timestamp = datetime.datetime.now().strftime("%H%M%S")
        filename = f"worker_{worker_id}_{violation_type.replace(' ', '_').lower()}_{timestamp}.jpg"
        save_path = os.path.join(date_dir, filename)
        
        # Save the image
        cv2.imwrite(save_path, frame)
        logger.info(f"Saved violation screenshot: {save_path}")
        return save_path

    def send_external_notifications(self, worker_id, violation_type, confidence, camera_name, severity):
        """Sends alerts to external channels (Slack, Email, etc.)."""
        message = (
            f"⚠️ *SAFETY VIOLATION ALERT* ⚠️\n"
            f"• *Camera:* {camera_name}\n"
            f"• *Worker ID:* Worker {worker_id}\n"
            f"• *Violation:* {violation_type}\n"
            f"• *Severity:* {severity}\n"
            f"• *Confidence:* {confidence:.1%}\n"
            f"• *Time:* {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
        )
        
        # Slack Notification
        if self.enable_slack and self.slack_webhook_url:
            self._send_slack_alert(message)
            
        # Email Notification (Stub)
        if self.enable_email and self.email_recipient:
            self._send_email_alert(message)
            
        # Console output
        logger.warning(f"[ALERT] Worker {worker_id} - {violation_type} ({severity}) detected at {camera_name}!")

    def _send_slack_alert(self, message):
        """Sends alert message to a Slack channel via Webhook."""
        try:
            payload = {"text": message}
            headers = {"Content-Type": "application/json"}
            response = requests.post(self.slack_webhook_url, data=json.dumps(payload), headers=headers, timeout=5)
            if response.status_code != 200:
                logger.error(f"Slack webhook failed with status {response.status_code}: {response.text}")
        except Exception as e:
            logger.error(f"Failed to send Slack alert: {e}")

    def _send_email_alert(self, message):
        """Sends alert message via SMTP server."""
        if not self.smtp_user or not self.smtp_password or not self.email_recipient:
            logger.warning("[EMAIL] SMTP credentials or recipient not configured. Logging outbox to console.")
            logger.info(f"[EMAIL SEND] Outbox for {self.email_recipient}: {message}")
            return

        try:
            import smtplib
            from email.mime.text import MIMEText
            from email.mime.multipart import MIMEMultipart
            
            msg = MIMEMultipart()
            msg['From'] = self.smtp_from
            msg['To'] = self.email_recipient
            msg['Subject'] = '🚧 CONSTRUCTION SITE SAFETY MONITORING ALERT 🚧'
            
            msg.attach(MIMEText(message, 'plain'))
            
            # Secure connection via SMTP TLS
            server = smtplib.SMTP(self.smtp_server, self.smtp_port)
            server.starttls()
            server.login(self.smtp_user, self.smtp_password)
            server.sendmail(self.smtp_from, self.email_recipient, msg.as_string())
            server.quit()
            logger.info(f"[SUCCESS] Email alert sent to {self.email_recipient}")
        except Exception as e:
            logger.error(f"[ERROR] Failed to send email alert: {e}")
