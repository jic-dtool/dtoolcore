"""Signatures: who vouches for a frozen dataset.

Freezing turns a proto dataset into a dataset: the manifest is written and
the content can no longer change. A *signature* is a statement about such a
dataset by someone who proved who they are, e.g. "I, the holder of this
ORCID iD, am the creator of this dataset". Signatures are records of their
own, added next to the dataset after it has been frozen. Nothing else in the
dataset changes when it is signed; in particular the administrative metadata
of a frozen dataset is never rewritten.

Named creator
-------------

``creator_username`` in the administrative metadata is the name of the
account that created the dataset on some machine; it identifies nobody. A
proto dataset can in addition name the identity of its creator::

    creator_scheme   "orcid"
    creator_id       "https://orcid.org/0000-0002-1825-0097"

This is set before freezing (:meth:`dtoolcore.ProtoDataSet.put_creator`) and
frozen with the rest of the administrative metadata. It is a claim: anyone
who builds a dataset can name anyone. A signature is what backs it.

Signature record
----------------

A signature is stored write-once under a name derived from its token (see
:func:`signature_name`)::

    {
      "statement": {
        "version": "dtool-signature/1",
        "role": "creator",
        "uuid": "<UUID of the dataset>",
        "content_digest": "<digest of the items, see content_digest>",
        "scheme": "orcid",
        "subject": "https://orcid.org/0000-0002-1825-0097",
        "readme_digest": "<digest of the README when signing>"
      },
      "issuer": "https://orcid.org",
      "token": "<compact JWS>"
    }

The *statement* says who (``subject``) vouches for what (``uuid`` and
``content_digest``) in which ``role``. The *token* is a JSON Web Signature of
the *issuer* (the identity provider itself, e.g. ORCID, or a dserver
vouching for a login) that

- names the signer in ``sub``: either ``subject`` verbatim or the part of it
  after ``<issuer>/``,
- carries the :func:`statement_nonce`, a hash of the statement, in
  ``nonce``, which binds the token to the statement, and
- carries the time of signing in ``iat``.

Any number of signatures can be added to a dataset, by several people or by
several issuers for the same person. A signature stays valid for every copy
of the dataset, since it covers the UUID and the content, not the location.

The README is descriptive metadata that keeps evolving after a dataset has
been frozen, e.g. when metadata schemas change. A signature therefore never
breaks when the README changes: ``readme_digest`` only records which README
the signer saw, and verification reports whether it has changed since.

Verification
------------

dtoolcore stores and returns signatures, but has no cryptography:
:func:`verify_signature` checks that the statement is about the dataset and
delegates the token to a plugin registered in the
``dtool.signature_verifiers`` entry point group (e.g. dtool-identity-oidc).
A verifier is an object with two methods::

    def handles(self, issuer):
        '''Return True if tokens of the issuer can be verified.'''

    def verify(self, token, nonce, expected_id, issuer, keys=None):
        '''Return the claims of the token; raise if it is not valid.'''

:class:`dtoolcore.SignedDataSet` is a dataset whose signatures have been
verified when it was loaded.
"""

import base64
import hashlib
import json

CREATOR_KEYS = ("creator_scheme", "creator_id")

STATEMENT_VERSION = "dtool-signature/1"
ROLE_CREATOR = "creator"
VERIFIER_ENTRY_POINT_GROUP = "dtool.signature_verifiers"

_STATEMENT_REQUIRED_KEYS = (
    "version", "role", "uuid", "content_digest", "scheme", "subject")
_STATEMENT_OPTIONAL_KEYS = ("readme_digest",)


class SignatureVerificationError(Exception):
    """A signature is not valid for the dataset."""


class NoSignatureVerifierError(SignatureVerificationError):
    """No installed plugin can verify the signature."""


#############################################################################
# Named creator
#############################################################################

def creator_fields(admin_metadata):
    """Return the creator identity keys present in the admin metadata."""
    return {
        key: admin_metadata[key]
        for key in CREATOR_KEYS
        if admin_metadata.get(key) is not None
    }


def claim_fields(scheme, identifier):
    """Return the administrative metadata keys naming a creator.

    :param scheme: kind of identifier, e.g. "orcid"
    :param identifier: the identifier, e.g. "https://orcid.org/0000-..."
    :raises: ValueError if the scheme or the identifier is empty
    """
    return {
        "creator_scheme": _non_empty(
            scheme, "The scheme of an identity"),
        "creator_id": _non_empty(identifier, "An identity"),
    }


def _non_empty(value, what):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("{} must not be empty".format(what))
    return value.strip()


#############################################################################
# Statements
#############################################################################

def _sha256_hexdigest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _canonical_json(obj):
    return json.dumps(
        obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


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
    return _sha256_hexdigest(_canonical_json(
        {"hash_function": manifest.get("hash_function"), "items": items}))


def readme_digest(content):
    """Return a digest of the content of a README."""
    return _sha256_hexdigest((content or "").replace("\r\n", "\n"))


def statement(uuid, manifest, scheme, subject, role=ROLE_CREATOR,
              readme=None):
    """Return the statement a signer makes about a dataset.

    :param uuid: UUID of the dataset
    :param manifest: manifest of the dataset
    :param scheme: kind of identity of the signer, e.g. "orcid"
    :param subject: identity of the signer, e.g. "https://orcid.org/0000-..."
    :param role: what the signer vouches for being; "creator"
    :param readme: content of the README the signer sees; its digest is
                   recorded, but the README may change after signing
    :raises: ValueError if the scheme, subject or role is empty
    """
    result = {
        "version": STATEMENT_VERSION,
        "role": _non_empty(role, "The role of a signer"),
        "uuid": str(uuid),
        "content_digest": content_digest(manifest),
        "scheme": _non_empty(scheme, "The scheme of an identity"),
        "subject": _non_empty(subject, "An identity"),
    }
    if readme is not None:
        result["readme_digest"] = readme_digest(readme)
    return result


def validate_statement(statement):
    """Raise ValueError unless the statement is well formed."""
    if not isinstance(statement, dict):
        raise ValueError("The statement of a signature must be a dictionary")
    missing = [k for k in _STATEMENT_REQUIRED_KEYS if k not in statement]
    if missing:
        raise ValueError(
            "The statement of a signature lacks {}".format(", ".join(missing)))
    unknown = sorted(
        set(statement)
        - set(_STATEMENT_REQUIRED_KEYS) - set(_STATEMENT_OPTIONAL_KEYS))
    if unknown:
        raise ValueError(
            "Unknown keys in the statement of a signature: {}".format(
                ", ".join(unknown)))
    for key, value in statement.items():
        if not isinstance(value, str) or not value:
            raise ValueError(
                "'{}' in the statement of a signature must be a "
                "non-empty string".format(key))
    if statement["version"] != STATEMENT_VERSION:
        raise ValueError(
            "Unknown version of signature statement: {}".format(
                statement["version"]))


def statement_nonce(statement):
    """Return the nonce the token of a signature must carry.

    It is a hash of the statement: a token carrying it was issued for
    exactly this statement.
    """
    digest = hashlib.sha256(
        _canonical_json(statement).encode("utf-8")).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


#############################################################################
# Records
#############################################################################

def signature_record(statement, issuer, token):
    """Return a signature record.

    The record is stored as given: verifying the token is up to the caller
    (see :func:`verify_signature`).

    :param statement: statement that was signed, see :func:`statement`
    :param issuer: who signed the token, e.g. "https://orcid.org"
    :param token: compact JSON Web Signature of the issuer carrying the
                  :func:`statement_nonce`
    :raises: ValueError if the record is not well formed
    """
    validate_statement(statement)
    issuer = _non_empty(issuer, "The issuer of a signature").rstrip("/")
    if not isinstance(token, str) or token.count(".") != 2:
        raise ValueError("The token of a signature must be a compact JWS")
    return {"statement": dict(statement), "issuer": issuer, "token": token}


def validate_record(record):
    """Raise ValueError unless the signature record is well formed."""
    if not isinstance(record, dict):
        raise ValueError("A signature must be a dictionary")
    try:
        signature_record(record["statement"], record["issuer"],
                         record["token"])
    except KeyError as e:
        raise ValueError("The signature lacks {}".format(e))


def signature_name(token):
    """Return the name a signature is stored under.

    The name is derived from the token, so that storing a signature again
    does not add a second copy.
    """
    return _sha256_hexdigest(token)[:32]


def subject_matches(identity, issuer, subject):
    """Return True if a token of the issuer for the subject names the identity.

    The subject is either the identity verbatim or the part of it following
    ``<issuer>/``: ORCID issues tokens for "0000-0002-1825-0097" as
    "https://orcid.org", the identity is
    "https://orcid.org/0000-0002-1825-0097".
    """
    if not identity or not subject:
        return False
    if subject == identity:
        return True
    return bool(issuer) and identity == "{}/{}".format(
        issuer.rstrip("/"), subject)


#############################################################################
# Verification
#############################################################################

def check_statement(statement, uuid, manifest):
    """Check that a statement is about a dataset and its content.

    This involves no cryptography: it says what a token would vouch for, not
    that anyone signed it.

    :raises: SignatureVerificationError
    """
    try:
        validate_statement(statement)
    except ValueError as e:
        raise SignatureVerificationError(str(e))
    if statement["uuid"] != str(uuid):
        raise SignatureVerificationError(
            "The signature is for dataset {}, not for {}".format(
                statement["uuid"], uuid))
    if statement["content_digest"] != content_digest(manifest):
        raise SignatureVerificationError(
            "The signature is for different content: the items of the "
            "dataset do not match the signed digest")


def _verifiers():
    from importlib.metadata import entry_points
    return [
        entrypoint.load()()
        for entrypoint in entry_points(group=VERIFIER_ENTRY_POINT_GROUP)
    ]


def verify_signature(record, uuid, manifest, readme=None, keys=None):
    """Verify a signature of a dataset.

    :param record: signature record, see :func:`signature_record`
    :param uuid: UUID of the dataset
    :param manifest: manifest of the dataset
    :param readme: current content of the README, to report whether it
                   changed since signing
    :param keys: public keys of the issuer (as a JSON Web Key Set) to use
                 instead of fetching them, e.g. from an archive
    :returns: dictionary describing the verified signature: "role",
              "scheme", "subject", "issuer", "signed_at" (timestamp),
              "readme_changed" (True, False, or None if unknown) and
              "claims" (of the token)
    :raises: NoSignatureVerifierError if no installed plugin handles the
             issuer; SignatureVerificationError if the signature is not
             valid for the dataset
    """
    try:
        validate_record(record)
    except ValueError as e:
        raise SignatureVerificationError(str(e))
    statement = record["statement"]
    issuer = record["issuer"]
    check_statement(statement, uuid, manifest)

    claims = None
    for verifier in _verifiers():
        if verifier.handles(issuer):
            claims = verifier.verify(
                record["token"],
                nonce=statement_nonce(statement),
                expected_id=statement["subject"],
                issuer=issuer,
                keys=keys,
            )
            break
    else:
        raise NoSignatureVerifierError(
            "No plugin to verify signatures issued by {}; "
            "install dtool-identity-oidc".format(issuer))

    readme_changed = None
    if readme is not None and "readme_digest" in statement:
        readme_changed = statement["readme_digest"] != readme_digest(readme)

    return {
        "role": statement["role"],
        "scheme": statement["scheme"],
        "subject": statement["subject"],
        "issuer": issuer,
        "signed_at": float(claims["iat"]),
        "readme_changed": readme_changed,
        "claims": claims,
    }
