from bson import ObjectId
from bson.errors import InvalidId
from django.conf import settings
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from .mongo import get_collection
from .postgres import get_connection


class Mappers():

    QUOTE_REQUESTS = "customer-quote-requests"
    # In the quoting system's database: one document per quote PDF (quote_id + revision)
    QUOTE_DOCUMENTS = "quote_details"

    # Projects shown on the website, added on the Manage gallery page: section -> collection
    PROJECT_COLLECTIONS = {"kitchen": "website-kitchen", "bathroom": "website-bathroom"}

    def __init__(self):
        pass

    def insert_quote_request(self, document):
        return get_collection(self.QUOTE_REQUESTS).insert_one(document).inserted_id

    # In StoneFlow's database: one document per notification shown to a member of staff
    NOTIFICATIONS = "notifications"

    def insert_notifications(self, documents):
        return get_collection(self.NOTIFICATIONS, settings.MONGO_STONEFLOW_DATABASE).insert_many(documents).inserted_ids

    # Running numbers: one document per day of quote requests, _id "quote-requests-<YYYYMMDD>"
    COUNTERS = "counters"

    def next_quote_request_number(self, day):
        """The next number for the day's quote requests, starting at 1. The count is kept by
        MongoDB in one step, so two requests arriving together never get the same number."""
        counter = get_collection(self.COUNTERS).find_one_and_update(
            {"_id": f"quote-requests-{day}"},
            {"$inc": {"number": 1}},
            upsert=True,
            return_document=ReturnDocument.AFTER,
        )
        return counter["number"]

    # In StoneFlow's database: one document per email, which StoneFlow sends
    EMAILS = "email"

    def insert_email(self, document):
        return get_collection(self.EMAILS, settings.MONGO_STONEFLOW_DATABASE).insert_one(document).inserted_id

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

    def insert_project(self, section, document):
        return get_collection(self.PROJECT_COLLECTIONS[section]).insert_one(document).inserted_id

    def find_projects(self, section):
        """The section's projects, newest first."""
        return list(get_collection(self.PROJECT_COLLECTIONS[section]).find().sort([("created_at", -1), ("_id", -1)]))

    def delete_project(self, section, project_id):
        """Returns whether a project was deleted."""
        try:
            project_id = ObjectId(project_id)
        except (InvalidId, TypeError):
            return False
        return get_collection(self.PROJECT_COLLECTIONS[section]).delete_one({"_id": project_id}).deleted_count > 0

    def is_project_picture(self, file_name):
        """Whether any saved project, in any section, uses the picture."""
        return any(
            get_collection(collection).count_documents({"pictures.file_name": file_name}, limit=1)
            for collection in self.PROJECT_COLLECTIONS.values()
        )

    # One document per page of the website, saved by the quoting system's Manage Website page.
    # The home page's is _id "homepage": {"background": <picture, as on a project> or None}
    SETTINGS = "website-settings"
    HOMEPAGE_ID = "homepage"

    def find_homepage_background(self):
        """File name of the picture chosen as the home page's background, or None for the site's own."""
        document = get_collection(self.SETTINGS).find_one({"_id": self.HOMEPAGE_ID}, {"background.file_name": 1})
        return ((document or {}).get("background") or {}).get("file_name") or None

    # In the security database: one document per request for an address the site does not have
    INCIDENTS = "incidents"

    def insert_incident(self, document):
        return get_collection(self.INCIDENTS, settings.MONGO_SECURITY_DATABASE).insert_one(document).inserted_id

    def find_incidents(self, ip, since):
        """The address's incidents after the given time, oldest first."""
        return list(
            get_collection(self.INCIDENTS, settings.MONGO_SECURITY_DATABASE)
            .find({"ip": ip, "attempted_at": {"$gt": since}})
            .sort("attempted_at", 1)
        )

    def index_incidents(self):
        """Keeps counting one address's incidents quick however many are recorded."""
        get_collection(self.INCIDENTS, settings.MONGO_SECURITY_DATABASE).create_index([("ip", 1), ("attempted_at", 1)])

    # In the security database: one document per IP address that repeated the offence, with the
    # address as its _id. While "blocked" is true every request from the address is refused
    CULPRITS = "culprits"

    def find_culprit(self, ip):
        return get_collection(self.CULPRITS, settings.MONGO_SECURITY_DATABASE).find_one({"_id": ip})

    def find_blocked_culprits(self):
        return list(get_collection(self.CULPRITS, settings.MONGO_SECURITY_DATABASE).find({"blocked": True}).sort("blocked_at", 1))

    def block_culprit(self, ip, document):
        """Adds the address to the culprits, or blocks it again. False if it was blocked already."""
        try:
            get_collection(self.CULPRITS, settings.MONGO_SECURITY_DATABASE).update_one(
                {"_id": ip, "blocked": {"$ne": True}},
                {"$set": {**document, "blocked": True}, "$inc": {"times_blocked": 1}, "$unset": {"allowed_at": ""}},
                upsert=True,
            )
        except DuplicateKeyError:
            # Blocked a moment ago by another request from the same address
            return False
        return True

    def refuse_culprit(self, ip, refused_at):
        """Whether the address is blocked. If it is, the refused request is counted on its document."""
        return get_collection(self.CULPRITS, settings.MONGO_SECURITY_DATABASE).find_one_and_update(
            {"_id": ip, "blocked": True},
            {"$inc": {"refused_requests": 1}, "$set": {"last_refused_at": refused_at}},
            projection={"_id": 1},
        ) is not None

    def allow_culprit(self, ip, allowed_at):
        """Lets a blocked address in again; its document stays as a record. False if it was not blocked."""
        return get_collection(self.CULPRITS, settings.MONGO_SECURITY_DATABASE).update_one(
            {"_id": ip, "blocked": True},
            {"$set": {"blocked": False, "allowed_at": allowed_at}},
        ).modified_count > 0
