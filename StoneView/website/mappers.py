from .mongo import get_collection
from .postgres import get_connection


class Mappers():

    QUOTE_REQUESTS = "customer-quote-requests"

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
