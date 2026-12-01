from .mongo import get_collection


class Mappers():

    QUOTE_REQUESTS = "customer-quote-requests"

    def __init__(self):
        pass

    def insert_quote_request(self, document):
        return get_collection(self.QUOTE_REQUESTS).insert_one(document).inserted_id
