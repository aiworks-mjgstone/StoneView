from django.conf import settings

from .mongo import get_collection
from .postgres import get_connection


class Mappers():

    QUOTE_REQUESTS = "customer-quote-requests"
    # In the quoting system's database: one document per quote PDF (quote_id + revision)
    QUOTE_DOCUMENTS = "quote_details"

    def __init__(self):
        pass

    def insert_quote_request(self, document):
        return get_collection(self.QUOTE_REQUESTS).insert_one(document).inserted_id

    def find_customers_by_email(self, email):
        """Customers in PostgreSQL whose email matches, ignoring case and surrounding spaces."""
        with get_connection() as connection:
            return connection.execute(
                "SELECT customer_id, customer_name, phone, email FROM customers"
                " WHERE lower(trim(email)) = %s ORDER BY customer_id",
                (email.strip().lower(),),
            ).fetchall()

    QUOTE_COLUMNS = "quote_id, quote_name, status, revision, created_date"

    def find_quotes_by_customer(self, customer_id):
        """The customer's quotes in PostgreSQL, newest first."""
        with get_connection() as connection:
            return connection.execute(
                f"SELECT {self.QUOTE_COLUMNS} FROM quote_details WHERE customer_id = %s"
                " ORDER BY created_date DESC NULLS LAST, quote_id DESC",
                (customer_id,),
            ).fetchall()

    def find_quote(self, customer_id, quote_id):
        """One quote, only if it belongs to the customer."""
        with get_connection() as connection:
            return connection.execute(
                f"SELECT {self.QUOTE_COLUMNS} FROM quote_details WHERE customer_id = %s AND quote_id = %s",
                (customer_id, quote_id),
            ).fetchone()

    def find_customer(self, customer_id):
        """The customer's contact details, used to prefill the acceptance form."""
        with get_connection() as connection:
            return connection.execute(
                "SELECT customer_id, customer_name, company_name, phone, email, address"
                " FROM customers WHERE customer_id = %s",
                (customer_id,),
            ).fetchone()

    def _quote_documents(self):
        return get_collection(self.QUOTE_DOCUMENTS, settings.MONGO_QUOTES_DATABASE)

    def find_approved_quote_locations(self, customer_id):
        """Returns {(quote_id, revision): approved_quote_location} for the customer's accepted quotes."""
        documents = self._quote_documents().find(
            {"customer_id": customer_id, "approved_quote_location": {"$nin": [None, ""]}},
            {"quote_id": 1, "revision": 1, "approved_quote_location": 1},
        )
        return {(doc["quote_id"], doc["revision"]): doc["approved_quote_location"] for doc in documents}

    def set_approved_quote_location(self, quote_id, revision, location):
        """Records where the signed copy is on the quote's document. Returns whether a document was found."""
        result = self._quote_documents().update_one(
            {"quote_id": quote_id, "revision": revision},
            {"$set": {"approved_quote_location": location}},
        )
        return result.matched_count > 0
