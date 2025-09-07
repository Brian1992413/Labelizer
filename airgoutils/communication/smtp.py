import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

DEBUG = False
MAX_RETRIES = 3
SMTP_GMAIL = 'smtp.gmail.com'


class EmailMessage(object):
    def __init__(self, from_addr, to_addrs, subject, body):
        self.message = MIMEMultipart()
        self.message['From'] = from_addr
        self.message['To'] = ", ".join(to_addrs)
        self.message['Subject'] = subject
        self.message.attach(MIMEText(body, 'plain'))

    def to_string(self):
        return self.message.as_string()

    def __repr__(self):
        return self.message.as_string()


class EmailSender(object):
    def __init__(self, host=SMTP_GMAIL, port=587, **kwargs):
        self.host = host
        self.port = port

        self.logger = kwargs.get("logger", None)

        try:
            self.err_log = kwargs["errorlogger"]
        except KeyError:
            self.err_log = None

        try:
            self.logger.i("trying to connect to %s" % self.host)
        except AttributeError:
            print("trying to connect to %s" % self.host)
        self.server = smtplib.SMTP(self.host, self.port)
        if DEBUG:
            self.server.set_debuglevel(1)
        self.__sync__()
        # self.server.connect(self.host, self.port)
        try:
            self.logger.i("successfully connected to %s" % host)
        except AttributeError:
            print("successfully connected to %s" % host)
        self.auth = False
        self.user = None
        self.password = None

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.server.quit()

    def __reconnect__(self):
        self.server = smtplib.SMTP(self.host, self.port)
        self.__sync__()
        self.auth = False
        self.authenticate(self.user, self.password)

    def __sync__(self):
        self.server.ehlo()
        self.server.starttls()
        self.server.ehlo()

    def authenticate(self, user, password):
        try:
            self.logger.i("Logging in as %s" % user)
        except AttributeError:
            print("Logging in as %s" % user)
        # Try logging in as user, password
        try:
            self.server.login(user=user,
                              password=password)
            try:
                self.logger.i("log in successful")
            except AttributeError:
                print("log in successful")
            self.user = user
            self.password = password
            self.auth = True

        except smtplib.SMTPAuthenticationError:
            try:
                self.logger.x("Wrong login credentials")
            except AttributeError:
                print("Wrong login credentials")

    def send(self, from_addr, to_addrs, subject='', message=''):
        if not self.auth:
            try:
                self.logger.e("Authentication required")
            except AttributeError:
                print("Authentication required")
            return False

        # TODO: check with asserts
        # assert len(to_addrs) > 0

        msg = EmailMessage(from_addr,
                           to_addrs,
                           subject,
                           message)
        send_message = msg.to_string()

        # Login first and then send the email
        self.server.login(user=self.user,
                          password=self.password)
        sent = False
        tries = 0
        while (not sent) or tries < MAX_RETRIES:
            try:
                self.server.sendmail(from_addr=from_addr,
                                     to_addrs=to_addrs,
                                     msg=send_message)
                sent = True
                try:
                    self.logger.i("Message sent correctly to %s" % ", ".join(
                        to_addrs))
                except AttributeError:
                    print("Message sent correctly to %s" % ", ".join(to_addrs))
                break
            except Exception:
                try:
                    self.logger.x("An Error occurred when sending email")
                except AttributeError:
                    print("An Error occurred when sending email")
                self.__reconnect__()
            finally:
                tries += 1
        return sent


# ---- Main test function ----
if __name__ == '__main__':
    from time import sleep

    num_messages = 1

    user = 'airgophone'
    password = 'AIRFI2014'
    from_email = 'airgophone@gmail.com'
    to_email = ['airgophone@gmail.com']

    sender = EmailSender()
    sender.authenticate(user=user, password=password)

    subject = 'Python email for you'
    message = "This mail has been sent via Air-Fi SMTP python module."

    for _ in range(num_messages):

        if sender.send(from_addr=from_email,
                       to_addrs=to_email,
                       subject=subject,
                       message=message):
            print("Success!")

        sleep(60)
