from Crypto.Cipher import AES
import base64

ENCODING = "utf-8"
STRONG_METHOD = AES.MODE_CBC
WEAK_METHOD = AES.MODE_ECB
IV = 'This is an IV456'
strong = False


class CryptoPassword(object):
    def __init__(self):
        self.key = base64.b64encode("12345Air-Fi54321".encode(ENCODING))
        if strong:
            self.cipher = AES.new(self.key, STRONG_METHOD, IV)
        else:
            self.cipher = AES.new(self.key, WEAK_METHOD)

    def get_encrypted_password(self, raw_pass):
        if len(raw_pass) % 16:
            just = len(raw_pass) + (16 - len(raw_pass) % 16)
            raw_pass = raw_pass.rjust(just)
        encrypted = self.cipher.encrypt(raw_pass)
        encoded = base64.b64encode(encrypted)
        return str(encoded, ENCODING)

    def get_decrypted_password(self, encoded_pass):
        print(encoded_pass)
        decoded = base64.b64decode(encoded_pass)
        decrypted = self.cipher.decrypt(decoded)
        return str(decrypted.strip(), ENCODING)
