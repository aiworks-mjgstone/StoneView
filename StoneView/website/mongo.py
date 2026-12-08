from functools import lru_cache

from django.conf import settings
from pymongo import MongoClient


@lru_cache(maxsize=1)
def get_client():
    return MongoClient(settings.MONGO_URI)


def get_collection(name, database=None):
    return get_client()[database or settings.MONGO_DATABASE][name]
