"""Administrator use cases and authorization policy."""
from ..data_sources import admin as store

class DuplicateTeeTime(Exception): pass

def create_tee_time(date_time, actor_role):
    if actor_role != "admin":
        raise PermissionError
    if store.tee_time_exists(date_time):
        raise DuplicateTeeTime
    return store.add_tee_time(date_time)

def email_outbox(actor_role):
    if actor_role != "admin":
        raise PermissionError
    return store.list_outbox()
