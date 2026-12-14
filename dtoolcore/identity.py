"""Identity of the creator of a dataset.

``creator_username`` in the administrative metadata is the name of the
account that created the dataset on some machine; it identifies nobody. The
keys below add an actual identity, e.g. an ORCID iD. They are the only part
of the administrative metadata that may change after a dataset is frozen,
because the identity is typically only established later, when the dataset
reaches a server its creator has logged in to.

Record
------

All keys are absent until a creator is set::

    creator_scheme               "orcid"
    creator_id                   "https://orcid.org/0000-0002-1825-0097"
    creator_set_at               1765400000.0
    creator_confirmed_at         1765486400.0
    creator_confirmation_issuer  "https://orcid.org"
    creator_confirmation_token   "<compact JWS>"

``creator_scheme`` names the kind of identifier, ``creator_id`` is the
identifier and ``creator_set_at`` the time it was put into the dataset.
A record with only these three keys is a *claim*: anyone who can write to
the dataset can make it.

The three ``creator_confirm*`` keys turn the claim into a *confirmed*
identity: someone who proved to the issuer that they hold ``creator_id``
stated that they are the creator of this very dataset. The token is a JSON
Web Signature by the issuer (the identity provider itself, e.g. ORCID, or a
dserver vouching for a login) that

- names the identity in ``sub``: either ``creator_id`` verbatim or the part
  of it after ``<issuer>/``,
- carries the :func:`confirmation_nonce` of the dataset in ``nonce``, which
  binds the statement to the dataset and its content, and
- carries the time of the statement in ``iat``, repeated in
  ``creator_confirmed_at``.

The keys are plain copies of what the token says; the token is the proof.
dtoolcore stores and returns the record, but has no cryptography:
:func:`verify_creator` delegates to a plugin registered in the
``dtool.identity_verifiers`` entry point group (e.g. dtool-identity-oidc).
A verifier is an object with two methods::

    def handles(self, issuer):
        '''Return True if tokens of the issuer can be verified.'''

    def verify(self, token, nonce, expected_id, issuer, keys=None):
        '''Return the claims of the token; raise if it is not valid.'''
"""

import base64
import datetime
import hashlib
import json

import dtoolcore.utils

CREATOR_KEYS = (
    "creator_scheme",
    "creator_id",
    "creator_set_at",
    "creator_confirmed_at",
    "creator_confirmation_issuer",
    "creator_confirmation_token",
)
CLAIM_KEYS = CREATOR_KEYS[:3]
CONFIRMATION_KEYS = CREATOR_KEYS[3:]

NONCE_VERSION = "dtool-creator/1"
VERIFIER_ENTRY_POINT_GROUP = "dtool.identity_verifiers"


class IdentityVerificationError(Exception):
    """The confirmation of a creator identity is not valid."""


class NoIdentityVerifierError(IdentityVerificationError):
    """No installed plugin can verify the confirmation."""


def creator_fields(admin_metadata):
    """Return the creator identity keys present in the admin metadata."""
    return {
        key: admin_metadata[key]
        for key in CREATOR_KEYS
        if admin_metadata.get(key) is not None
    }


def has_claim(admin_metadata):
    """Return True if a creator identity has been set."""
    return admin_metadata.get("creator_id") is not None


def has_confirmation(admin_metadata):
    """Return True if the creator identity carries a confirmation.

    This says nothing about whether the confirmation is valid; see
    :func:`verify_creator`.
    """
    return has_claim(admin_metadata) and all(
        admin_metadata.get(key) is not None for key in CONFIRMATION_KEYS
    )


def claim_fields(scheme, identifier, set_at=None):
    """Return the keys of an unconfirmed creator identity.

    :param scheme: kind of identifier, e.g. "orcid"
    :param identifier: the identifier, e.g. "https://orcid.org/0000-..."
    :param set_at: time the identity was set, as a datetime or a timestamp
                   (default: now)
    """
    if not isinstance(scheme, str) or not scheme.strip():
        raise ValueError("The scheme of a creator identity must not be empty")
    if not isinstance(identifier, str) or not identifier.strip():
        raise ValueError("A creator identity must not be empty")
    return {
        "creator_scheme": scheme.strip(),
        "creator_id": identifier.strip(),
        "creator_set_at": _timestamp(set_at),
    }


def confirmation_fields(issuer, token, confirmed_at):
    """Return the keys confirming a creator identity.

    :param issuer: who signed the token, e.g. "https://orcid.org"
    :param token: compact JSON Web Signature of the issuer
    :param confirmed_at: time of the confirmation (``iat`` of the token), as
                         a datetime or a timestamp
    """
    if not isinstance(issuer, str) or not issuer.strip():
        raise ValueError("The issuer of a confirmation must not be empty")
    if not isinstance(token, str) or token.count(".") != 2:
        raise ValueError("The confirmation token must be a compact JWS")
    if confirmed_at is None:
        raise ValueError("The time of the confirmation is required")
    return {
        "creator_confirmed_at": _timestamp(confirmed_at),
        "creator_confirmation_issuer": issuer.strip().rstrip("/"),
        "creator_confirmation_token": token,
    }


def _timestamp(value):
    if value is None:
        value = datetime.datetime.now(datetime.timezone.utc)
    if isinstance(value, datetime.datetime):
        return dtoolcore.utils.timestamp(value)
    return float(value)


def content_digest(manifest):
    """Return a digest of the content of a dataset.

    The digest covers the relative path, size and hash of every item and the
    name of the hash function. It leaves out what may differ between copies
    of a dataset: the item timestamps and the dtoolcore version.
    """
    items = sorted(
        [item["relpath"], int(item["size_in_bytes"]), item["hash"]]
        for item in manifest["items"].values()
    )
    canonical = json.dumps(
        {"hash_function": manifest.get("hash_function"), "items": items},
        sort_keys=True, separators=(",", ":"), ensure_ascii=False,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def confirmation_nonce(uuid, manifest, creator_id):
    """Return the nonce a confirmation of the creator identity must carry.

    It is a hash of the UUID of the dataset, the :func:`content_digest` and
    the identity. A token carrying it was issued for this identity, this
    dataset and this content; it stays valid for every copy of the dataset.
    """
    text = "\n".join(
        [NONCE_VERSION, str(uuid), content_digest(manifest), creator_id])
    digest = hashlib.sha256(text.encode("utf-8")).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


def subject_matches(creator_id, issuer, subject):
    """Return True if a token of the issuer for the subject names the creator.

    The subject is either the identity verbatim or the part of it following
    ``<issuer>/``: ORCID issues tokens for "0000-0002-1825-0097" as
    "https://orcid.org", the identity is
    "https://orcid.org/0000-0002-1825-0097".
    """
    if not creator_id or not subject:
        return False
    if subject == creator_id:
        return True
    return bool(issuer) and creator_id == "{}/{}".format(
        issuer.rstrip("/"), subject)


def _verifiers():
    from importlib.metadata import entry_points
    return [
        entrypoint.load()()
        for entrypoint in entry_points(group=VERIFIER_ENTRY_POINT_GROUP)
    ]


def verify_creator(admin_metadata, manifest, keys=None):
    """Verify the confirmation of the creator identity of a dataset.

    :param admin_metadata: administrative metadata of the dataset
    :param manifest: manifest of the dataset
    :param keys: public keys of the issuer (as a JSON Web Key Set) to use
                 instead of fetching them, e.g. from an archive
    :returns: the claims of the confirmation token
    :raises: NoIdentityVerifierError if no installed plugin handles the
             issuer; IdentityVerificationError if there is no confirmation
             or it is not valid
    """
    if not has_claim(admin_metadata):
        raise IdentityVerificationError("The dataset has no creator identity")
    if not has_confirmation(admin_metadata):
        raise IdentityVerificationError(
            "The creator identity has not been confirmed")

    issuer = admin_metadata["creator_confirmation_issuer"]
    creator_id = admin_metadata["creator_id"]
    nonce = confirmation_nonce(admin_metadata["uuid"], manifest, creator_id)

    for verifier in _verifiers():
        if verifier.handles(issuer):
            return verifier.verify(
                admin_metadata["creator_confirmation_token"],
                nonce=nonce,
                expected_id=creator_id,
                issuer=issuer,
                keys=keys,
            )
    raise NoIdentityVerifierError(
        "No plugin to verify confirmations issued by {}; "
        "install dtool-identity-oidc".format(issuer))
