"""Identity used to key private learning data in the local edition."""

LOCAL_USER_ID = 1
"""The provisioned local user.

Phase 1 stores private learning data against a single local user. When
authentication arrives, the server derives the user id from the verified
session; nothing in this constant predefines that mechanism.
"""
