"""Test signatures of datasets and the identity of the creator."""

import json
import os

import pytest

from . import (
    TEST_SAMPLE_DATA,
    tmp_uri_fixture,  # NOQA
)

ORCID = "https://orcid.org/0000-0002-1825-0097"
OTHER_ORCID = "https://orcid.org/0000-0001-5109-3700"
ISSUER = "https://orcid.org"
TOKEN = "aGVhZGVy.cGF5bG9hZA.c2lnbmF0dXJl"
OTHER_TOKEN = "aGVhZGVy.cGF5bG9hZA.b3RoZXI"


def _proto_dataset(base_uri, name="test_dataset"):
    import dtoolcore

    proto_dataset = dtoolcore.generate_proto_dataset(
        admin_metadata=dtoolcore.generate_admin_metadata(name),
        base_uri=base_uri,
    )
    proto_dataset.create()
    proto_dataset.put_item(
        os.path.join(TEST_SAMPLE_DATA, "tiny.png"), "tiny.png")
    proto_dataset.put_readme("---\nproject: test\n")
    return proto_dataset


def _frozen_dataset(base_uri, name="test_dataset"):
    import dtoolcore

    proto_dataset = _proto_dataset(base_uri, name)
    proto_dataset.freeze()
    return dtoolcore.DataSet.from_uri(proto_dataset.uri)


class Verifier:
    """Verifier accepting the tokens it is told to accept."""

    def __init__(self, valid_tokens=(TOKEN, OTHER_TOKEN)):
        self.valid_tokens = valid_tokens
        self.calls = []

    def handles(self, issuer):
        return issuer == ISSUER

    def verify(self, token, nonce, expected_id, issuer, keys=None):
        import dtoolcore.signature

        self.calls.append(dict(
            token=token, nonce=nonce, expected_id=expected_id,
            issuer=issuer, keys=keys))
        if token not in self.valid_tokens:
            raise dtoolcore.signature.SignatureVerificationError("bad token")
        return {"iss": issuer, "sub": expected_id, "nonce": nonce,
                "iat": 1765400000 + self.valid_tokens.index(token)}


@pytest.fixture
def verifier(monkeypatch):
    import dtoolcore.signature

    verifier = Verifier()
    monkeypatch.setattr(dtoolcore.signature, "_verifiers", lambda: [verifier])
    return verifier


# Named creator.

def test_no_creator_by_default(tmp_uri_fixture):  # NOQA
    dataset = _frozen_dataset(tmp_uri_fixture)
    assert dataset.creator == {}
    assert "creator_id" not in dataset.admin_metadata


def test_put_creator_is_frozen_with_the_dataset(tmp_uri_fixture):  # NOQA
    import dtoolcore

    proto_dataset = _proto_dataset(tmp_uri_fixture)
    proto_dataset.put_creator("orcid", ORCID)
    assert dtoolcore.ProtoDataSet.from_uri(proto_dataset.uri).creator == {
        "creator_scheme": "orcid", "creator_id": ORCID}
    proto_dataset.freeze()

    dataset = dtoolcore.DataSet.from_uri(proto_dataset.uri)
    assert dataset.creator == {"creator_scheme": "orcid", "creator_id": ORCID}


def test_put_creator_before_create(tmp_uri_fixture):  # NOQA
    import dtoolcore

    proto_dataset = dtoolcore.generate_proto_dataset(
        admin_metadata=dtoolcore.generate_admin_metadata("test_dataset"),
        base_uri=tmp_uri_fixture,
    )
    proto_dataset.put_creator("orcid", ORCID)
    proto_dataset.create()
    proto_dataset.put_readme("")
    proto_dataset.freeze()

    dataset = dtoolcore.DataSet.from_uri(proto_dataset.uri)
    assert dataset.creator["creator_id"] == ORCID


def test_put_creator_rejects_empty_identity(tmp_uri_fixture):  # NOQA
    import dtoolcore

    proto_dataset = _proto_dataset(tmp_uri_fixture)
    with pytest.raises(dtoolcore.DtoolCoreValueError):
        proto_dataset.put_creator("orcid", " ")
    with pytest.raises(dtoolcore.DtoolCoreValueError):
        proto_dataset.put_creator("", ORCID)
    assert proto_dataset.creator == {}


def test_creator_cannot_be_put_after_freezing(tmp_uri_fixture):  # NOQA
    import dtoolcore

    proto_dataset = _proto_dataset(tmp_uri_fixture)
    stale = dtoolcore.ProtoDataSet.from_uri(proto_dataset.uri)
    proto_dataset.freeze()

    # A frozen dataset has no means to name a creator...
    dataset = dtoolcore.DataSet.from_uri(proto_dataset.uri)
    assert not hasattr(dataset, "put_creator")
    # ... and neither the object that froze it nor a stale one can.
    with pytest.raises(dtoolcore.DtoolCoreFrozenDataSetError):
        proto_dataset.put_creator("orcid", ORCID)
    with pytest.raises(dtoolcore.DtoolCoreFrozenDataSetError):
        stale.put_creator("orcid", ORCID)
    assert dtoolcore.DataSet.from_uri(dataset.uri).creator == {}


# Statements.

def test_statement_covers_dataset_content_and_signer(tmp_uri_fixture):  # NOQA
    import dtoolcore.signature

    dataset = _frozen_dataset(tmp_uri_fixture)
    statement = dataset.signature_statement("orcid", ORCID)

    assert statement == {
        "version": "dtool-signature/1",
        "role": "creator",
        "uuid": dataset.uuid,
        "content_digest": dtoolcore.signature.content_digest(
            dataset._manifest),
        "scheme": "orcid",
        "subject": ORCID,
        "readme_digest": dtoolcore.signature.readme_digest(
            "---\nproject: test\n"),
    }
    nonce = dtoolcore.signature.statement_nonce(statement)
    assert nonce == dtoolcore.signature.statement_nonce(dict(statement))
    for key in statement:
        changed = dict(statement, **{key: statement[key] + "x"})
        assert dtoolcore.signature.statement_nonce(changed) != nonce

    with pytest.raises(dtoolcore.DtoolCoreValueError):
        dataset.signature_statement("orcid", "")


def test_content_digest_ignores_timestamps_but_not_content():
    import dtoolcore.signature

    manifest = {
        "dtoolcore_version": "3.20.0",
        "hash_function": "md5sum_hexdigest",
        "items": {
            "a": {"relpath": "a.txt", "size_in_bytes": 1, "hash": "h1",
                  "utc_timestamp": 1.0},
            "b": {"relpath": "b.txt", "size_in_bytes": 2, "hash": "h2",
                  "utc_timestamp": 2.0},
        },
    }
    digest = dtoolcore.signature.content_digest(manifest)

    copy = json.loads(json.dumps(manifest))
    copy["dtoolcore_version"] = "4.0.0"
    copy["items"]["a"]["utc_timestamp"] = 99.0
    assert dtoolcore.signature.content_digest(copy) == digest

    for key, value in (("hash", "x"), ("size_in_bytes", 3),
                       ("relpath", "c.txt")):
        changed = json.loads(json.dumps(manifest))
        changed["items"]["a"][key] = value
        assert dtoolcore.signature.content_digest(changed) != digest


def test_subject_matches():
    from dtoolcore.signature import subject_matches

    assert subject_matches(ORCID, ISSUER, ORCID)
    assert subject_matches(ORCID, ISSUER, "0000-0002-1825-0097")
    assert subject_matches(ORCID, ISSUER + "/", "0000-0002-1825-0097")
    assert not subject_matches(ORCID, ISSUER, "0000-0001-5109-3700")
    assert not subject_matches(ORCID, "https://example.org",
                               "0000-0002-1825-0097")
    assert not subject_matches(ORCID, ISSUER, None)
    assert not subject_matches(None, ISSUER, None)


# Storing signatures.

def test_put_signature_adds_a_record_and_changes_nothing_else(tmp_uri_fixture):  # NOQA
    import dtoolcore
    from dtoolcore.storagebroker import DiskStorageBroker

    dataset = _frozen_dataset(tmp_uri_fixture)
    broker = DiskStorageBroker(dataset.uri)
    with open(broker.get_admin_metadata_key()) as fh:
        admin_metadata_before = fh.read()
    assert dataset.list_signature_names() == []

    statement = dataset.signature_statement("orcid", ORCID)
    name = dataset.put_signature(statement, ISSUER + "/", TOKEN)

    stored = dtoolcore.DataSet.from_uri(dataset.uri)
    assert stored.list_signature_names() == [name]
    assert stored.get_signature(name) == {
        "statement": statement, "issuer": ISSUER, "token": TOKEN}
    assert os.path.isfile(broker.get_signature_key(name))
    with open(broker.get_admin_metadata_key()) as fh:
        assert fh.read() == admin_metadata_before

    with pytest.raises(dtoolcore.DtoolCoreKeyError):
        stored.get_signature("nope")


def test_signatures_are_written_once_and_accumulate(tmp_uri_fixture):  # NOQA
    import dtoolcore
    from dtoolcore.storagebroker import DiskStorageBroker

    dataset = _frozen_dataset(tmp_uri_fixture)
    statement = dataset.signature_statement("orcid", ORCID)
    name = dataset.put_signature(statement, ISSUER, TOKEN)

    # The same signature again is the same signature.
    assert dataset.put_signature(statement, ISSUER, TOKEN) == name
    assert dataset.list_signature_names() == [name]

    # Another record is never written over a stored one.
    broker = DiskStorageBroker(dataset.uri)
    with pytest.raises(ValueError):
        broker.put_signature(name, {"statement": {}, "issuer": "x",
                                    "token": TOKEN})
    assert dataset.get_signature(name)["issuer"] == ISSUER

    # A second signer adds a second signature.
    other = dataset.put_signature(
        dataset.signature_statement("orcid", OTHER_ORCID), ISSUER,
        OTHER_TOKEN)
    assert dataset.list_signature_names() == sorted([name, other])
    assert not hasattr(dtoolcore.DataSet, "delete_signature")


def test_put_signature_rejects_malformed_and_foreign_signatures(tmp_uri_fixture):  # NOQA
    import dtoolcore

    dataset = _frozen_dataset(tmp_uri_fixture)
    other = _frozen_dataset(tmp_uri_fixture, "other_dataset")
    statement = dataset.signature_statement("orcid", ORCID)

    with pytest.raises(dtoolcore.DtoolCoreValueError):
        dataset.put_signature(statement, ISSUER, "not a token")
    with pytest.raises(dtoolcore.DtoolCoreValueError):
        dataset.put_signature(statement, "", TOKEN)
    with pytest.raises(dtoolcore.DtoolCoreValueError):
        dataset.put_signature({"subject": ORCID}, ISSUER, TOKEN)
    with pytest.raises(dtoolcore.DtoolCoreValueError):
        dataset.put_signature(dict(statement, extra="x"), ISSUER, TOKEN)
    # A statement about another dataset.
    with pytest.raises(dtoolcore.DtoolCoreValueError):
        other.put_signature(statement, ISSUER, TOKEN)
    # A statement about other content.
    with pytest.raises(dtoolcore.DtoolCoreValueError):
        dataset.put_signature(
            dict(statement, content_digest="0" * 64), ISSUER, TOKEN)
    assert dataset.list_signature_names() == []
    assert other.list_signature_names() == []


def test_storage_without_signatures(tmp_uri_fixture, monkeypatch):  # NOQA
    import dtoolcore
    from dtoolcore.storagebroker import BaseStorageBroker, DiskStorageBroker

    dataset = _frozen_dataset(tmp_uri_fixture)
    statement = dataset.signature_statement("orcid", ORCID)
    monkeypatch.setattr(DiskStorageBroker, "get_signature_key",
                        BaseStorageBroker.get_signature_key)
    monkeypatch.setattr(DiskStorageBroker, "list_signature_names",
                        BaseStorageBroker.list_signature_names)

    assert dataset.list_signature_names() == []
    with pytest.raises(dtoolcore.DtoolCoreTypeError):
        dataset.put_signature(statement, ISSUER, TOKEN)


# Verifying signatures.

def test_verify_signature(tmp_uri_fixture, verifier):  # NOQA
    import dtoolcore.signature

    dataset = _frozen_dataset(tmp_uri_fixture)
    statement = dataset.signature_statement("orcid", ORCID)
    name = dataset.put_signature(statement, ISSUER, TOKEN)

    verified = dataset.verify_signature(name, keys={"keys": []})

    assert verifier.calls == [dict(
        token=TOKEN, nonce=dtoolcore.signature.statement_nonce(statement),
        expected_id=ORCID, issuer=ISSUER, keys={"keys": []})]
    assert verified["name"] == name
    assert verified["role"] == "creator"
    assert verified["scheme"] == "orcid"
    assert verified["subject"] == ORCID
    assert verified["issuer"] == ISSUER
    assert verified["signed_at"] == 1765400000.0
    assert verified["readme_changed"] is False
    assert verified["claims"]["sub"] == ORCID


def test_signature_survives_a_change_of_the_readme(tmp_uri_fixture, verifier):  # NOQA
    dataset = _frozen_dataset(tmp_uri_fixture)
    name = dataset.put_signature(
        dataset.signature_statement("orcid", ORCID), ISSUER, TOKEN)

    dataset.put_readme("---\nproject: test\nschema: 2\n")

    verified = dataset.verify_signature(name)
    assert verified["subject"] == ORCID
    assert verified["readme_changed"] is True


def test_verify_signature_fails(tmp_uri_fixture, monkeypatch):  # NOQA
    import dtoolcore.signature
    from dtoolcore.signature import (
        NoSignatureVerifierError,
        SignatureVerificationError,
    )
    from dtoolcore.storagebroker import DiskStorageBroker

    dataset = _frozen_dataset(tmp_uri_fixture)
    statement = dataset.signature_statement("orcid", ORCID)
    name = dataset.put_signature(statement, ISSUER, TOKEN)

    # No plugin.
    monkeypatch.setattr(dtoolcore.signature, "_verifiers", lambda: [])
    with pytest.raises(NoSignatureVerifierError):
        dataset.verify_signature(name)
    assert dataset.verified_signatures() == []

    # The plugin rejects the token.
    monkeypatch.setattr(dtoolcore.signature, "_verifiers",
                        lambda: [Verifier(valid_tokens=())])
    with pytest.raises(SignatureVerificationError):
        dataset.verify_signature(name)

    # A record placed in storage that is about other content is rejected
    # before any token is looked at.
    verifier = Verifier()
    monkeypatch.setattr(dtoolcore.signature, "_verifiers", lambda: [verifier])
    broker = DiskStorageBroker(dataset.uri)
    broker.put_signature("forged", {
        "statement": dict(statement, content_digest="0" * 64),
        "issuer": ISSUER, "token": OTHER_TOKEN})
    with pytest.raises(SignatureVerificationError):
        dataset.verify_signature("forged")
    assert verifier.calls == []

    assert [v["name"] for v in dataset.verified_signatures()] == [name]


# Signed datasets.

def test_signed_dataset(tmp_uri_fixture, verifier):  # NOQA
    import dtoolcore

    dataset = _frozen_dataset(tmp_uri_fixture)

    with pytest.raises(dtoolcore.DtoolCoreUnsignedDataSetError):
        dtoolcore.SignedDataSet.from_uri(dataset.uri)

    first = dataset.put_signature(
        dataset.signature_statement("orcid", ORCID), ISSUER, TOKEN)
    second = dataset.put_signature(
        dataset.signature_statement("orcid", OTHER_ORCID), ISSUER,
        OTHER_TOKEN)

    signed = dtoolcore.SignedDataSet.from_uri(dataset.uri)
    assert isinstance(signed, dtoolcore.DataSet)
    assert [s["name"] for s in signed.signatures] == [first, second]
    assert signed.signers == [ORCID, OTHER_ORCID]
    assert signed.identifiers == dataset.identifiers

    # Signing is not recorded in the type: the dataset reads as before.
    assert dtoolcore.DataSet.from_uri(dataset.uri).admin_metadata["type"] \
        == "dataset"


def test_dataset_with_only_invalid_signatures_is_not_signed(tmp_uri_fixture, monkeypatch):  # NOQA
    import dtoolcore
    import dtoolcore.signature

    dataset = _frozen_dataset(tmp_uri_fixture)
    dataset.put_signature(
        dataset.signature_statement("orcid", ORCID), ISSUER, TOKEN)
    monkeypatch.setattr(dtoolcore.signature, "_verifiers",
                        lambda: [Verifier(valid_tokens=())])

    with pytest.raises(dtoolcore.DtoolCoreUnsignedDataSetError):
        dtoolcore.SignedDataSet.from_uri(dataset.uri)
    # It is a DtoolCoreTypeError, as for a proto dataset read as a dataset.
    with pytest.raises(dtoolcore.DtoolCoreTypeError):
        dtoolcore.SignedDataSet.from_uri(dataset.uri)


def test_proto_dataset_is_not_a_signed_dataset(tmp_uri_fixture):  # NOQA
    import dtoolcore

    proto_dataset = _proto_dataset(tmp_uri_fixture)
    with pytest.raises(dtoolcore.DtoolCoreTypeError):
        dtoolcore.SignedDataSet.from_uri(proto_dataset.uri)


# Copying.

def test_copy_keeps_creator_and_signatures(tmp_uri_fixture, verifier, tmp_path):  # NOQA
    import dtoolcore

    proto_dataset = _proto_dataset(tmp_uri_fixture)
    proto_dataset.put_creator("orcid", ORCID)
    proto_dataset.freeze()
    dataset = dtoolcore.DataSet.from_uri(proto_dataset.uri)
    name = dataset.put_signature(
        dataset.signature_statement("orcid", ORCID), ISSUER, TOKEN)

    dest_uri = dtoolcore.copy(dataset.uri, str(tmp_path))

    copy = dtoolcore.SignedDataSet.from_uri(dest_uri)
    assert copy.creator == dataset.creator
    assert copy.get_signature(name) == dataset.get_signature(name)
    assert copy.signers == [ORCID]
