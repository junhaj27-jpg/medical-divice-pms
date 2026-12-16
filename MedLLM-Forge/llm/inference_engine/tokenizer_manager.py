import codecs
from llm.custom_model.tokenizer import ByteTokenizer


class TokenizerManager:
    def __init__(self):
        self.tokenizer = ByteTokenizer()

    def encode(self, text):
        if not text or len(text) > 16000:
            raise ValueError("Nonempty prompt up to 16000 characters required")
        return self.tokenizer.encode(text)

    def decode(self, ids):
        return self.tokenizer.decode(ids)

    def token_label(self, token):
        if token in (0, 1, 2):
            return {0: "<pad>", 1: "<bos>", 2: "<eos>"}[token]
        return repr(bytes([token - 3]))

    @staticmethod
    def incremental_decoder():
        return codecs.getincrementaldecoder("utf-8")(errors="replace")
