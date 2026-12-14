"""Test the identity of the creator in the administrative metadata."""

import os

import pytest

from . import tmp_uri_fixture  # NOQA
from . import TEST_SAMPLE_DATA

ORCID = "https://orcid.org/0000-0002-1825-0097"
TOKEN = "aGVhZGVy.cGF5bG9hZA.c2lnbmF0dXJl"


def _frozen_dataset(base_uri, name="test_dataset"):
    import dtoolcore

    proto_dataset = dtoolcore.generate_proto_dataset(
        admin_metadata=dtoolcore.generate_admin_metadata(name),
        base_uri=base_uri,
    )
    proto_dataset.create()
    proto_dataset.put_item(
        os.path.join(TEST_SAMPLE_DATA, "tiny.png"), "tiny.png")
    proto_dataset.put_readme("---\nproject: test\n")
    proto_dataset.freeze()
    return dtoolcore.DataSet.from_uri(proto_dataset.uri)


def test_no_creator_by_default(tmp_uri_fixture):  # NOQA
    dataset = _frozen_dataset(tmp_uri_fixture)
    assert dataset.creator == {}
    assert "creator_id" not in dataset.admin_metadata


def test_put_creator_on_frozen_dataset(tmp_uri_fixture):  # NOQA
    import dtoolcore

    dataset = _frozen_dataset(tmp_uri_fixture)
    before = dict(dataset.admin_metadata)

    dataset.put_creator("orcid", ORCID)

    stored = dtoolcore.DataSet.from_uri(dataset.uri)
    assert stored.creator["creator_scheme"] == "orcid"
    assert stored.creator["creator_id"] == ORCID
    assert isinstance(stored.creator["creator_set_at"], float)
    assert set(stored.creator) == set(dtoolcore.identity.CLAIM_KEYS)

    # Nothing else in the administrative metadata changed.
    for key, value in before.items():
        assert stored.admin_metadata[key] == value
    assert stored.admin_metadata["type"] == "dataset"


def test_put_creator_on_proto_dataset_survives_freeze(tmp_uri_fixture):  # NOQA
    import dtoolcore

    proto_dataset = dtoolcore.generate_proto_dataset(
        admin_metadata=dtoolcore.generate_admin_metadata("test_dataset"),
        base_uri=tmp_uri_fixture,
    )
    # Before the dataset exists in storage the identity is kept in memory.
    proto_dataset.put_creator("orcid", ORCID)
    proto_dataset.create()
    proto_dataset.put_readme("")
    proto_dataset.freeze()

    dataset = dtoolcore.DataSet.from_uri(proto_dataset.uri)
    assert dataset.creator["creator_id"] == ORCID


def test_put_creator_rejects_empty_identity(tmp_uri_fixture):  # NOQA
    import dtoolcore

    dataset = _frozen_dataset(tmp_uri_fixture)
    with pytest.raises(dtoolcore.DtoolCoreValueError):
        dataset.put_creator("orcid", " ")
    with pytest.raises(dtoolcore.DtoolCoreValueError):
        dataset.put_creator("", ORCID)


def test_confirmation(tmp_uri_fixture):  # NOQA
    import dtoolcore

    dataset = _frozen_dataset(tmp_uri_fixture)

    with pytest.raises(dtoolcore.DtoolCoreValueError):
        dataset.put_creator_confirmation(
            "https://orcid.org", TOKEN, 1765486400.0)

    dataset.put_creator("orcid", ORCID)
    set_at = dataset.creator["creator_set_at"]
    dataset.put_creator_confirmation(
        "https://orcid.org/", TOKEN, 1765486400.0)

    stored = dtoolcore.DataSet.from_uri(dataset.uri)
    assert stored.creator == {
        "creator_scheme": "orcid",
        "creator_id": ORCID,
        "creator_set_at": set_at,
        "creator_confirmed_at": 1765486400.0,
        "creator_confirmation_issuer": "https://orcid.org",
        "creator_confirmation_token": TOKEN,
    }
    assert dtoolcore.identity.has_confirmation(stored.admin_metadata)


def test_confirmation_must_be_well_formed(tmp_uri_fixture):  # NOQA
    import dtoolcore

    dataset = _frozen_dataset(tmp_uri_fixture)
    dataset.put_creator("orcid", ORCID)
    with pytest.raises(dtoolcore.DtoolCoreValueError):
        dataset.put_creator_confirmation(
            "https://orcid.org", "not-a-token", 1765486400.0)
    with pytest.raises(dtoolcore.DtoolCoreValueError):
        dataset.put_creator_confirmation("https://orcid.org", TOKEN, None)
    assert not dtoolcore.identity.has_confirmation(dataset.admin_metadata)


def test_confirmed_creator_is_not_replaced(tmp_uri_fixture):  # NOQA
    import dtoolcore

    dataset = _frozen_dataset(tmp_uri_fixture)
    dataset.put_creator("orcid", ORCID)
    dataset.put_creator_confirmation(
        "https://orcid.org", TOKEN, 1765486400.0)

    other = "https://orcid.org/0000-0001-5109-3700"
    with pytest.raises(dtoolcore.DtoolCoreValueError):
        dataset.put_creator("orcid", other)
    assert dtoolcore.DataSet.from_uri(dataset.uri).creator["creator_id"] \
        == ORCID

    # Replacing drops the confirmation, which was for the other identity.
    dataset.put_creator("orcid", other, replace_confirmed=True)
    stored = dtoolcore.DataSet.from_uri(dataset.uri)
    assert stored.creator["creator_id"] == other
    assert set(stored.creator) == set(dtoolcore.identity.CLAIM_KEYS)


def test_storage_broker_only_updates_creator_keys(tmp_uri_fixture):  # NOQA
    dataset = _frozen_dataset(tmp_uri_fixture)
    with pytest.raises(ValueError):
        dataset._storage_broker.update_creator({"name": "hijacked"})
    with pytest.raises(ValueError):
        dataset._storage_broker.update_creator(
            {"creator_id": ORCID, "frozen_at": 0})


def test_copy_keeps_creator_and_nonce(tmp_uri_fixture):  # NOQA
    import dtoolcore

    src_base_uri = tmp_uri_fixture + "/src"
    dest_base_uri = tmp_uri_fixture + "/dest"
    for base_uri in (src_base_uri, dest_base_uri):
        os.mkdir(dtoolcore.utils.generous_parse_uri(base_uri).path)

    dataset = _frozen_dataset(src_base_uri)
    dataset.put_creator("orcid", ORCID)
    dataset.put_creator_confirmation(
        "https://orcid.org", TOKEN, 1765486400.0)

    copy = dtoolcore.DataSet.from_uri(
        dtoolcore.copy(dataset.uri, dest_base_uri))

    assert copy.creator == dataset.creator
    # A confirmation of the source holds for the copy.
    assert copy.creator_confirmation_nonce() \
        == dataset.creator_confirmation_nonce()


def test_nonce_binds_identity_dataset_and_content(tmp_uri_fixture):  # NOQA
    from dtoolcore.identity import confirmation_nonce, content_digest

    dataset = _frozen_dataset(tmp_uri_fixture)
    with pytest.raises(Exception):
        dataset.creator_confirmation_nonce()

    dataset.put_creator("orcid", ORCID)
    nonce = dataset.creator_confirmation_nonce()
    manifest = dataset._manifest
    assert nonce == confirmation_nonce(dataset.uuid, manifest, ORCID)
    assert len(nonce) == 43

    assert nonce != confirmation_nonce(dataset.uuid, manifest, ORCID + "X")
    assert nonce != confirmation_nonce("other-uuid", manifest, ORCID)

    # Item timestamps and the dtoolcore version differ between copies.
    relocated = {
        "dtoolcore_version": "0.0.0",
        "hash_function": manifest["hash_function"],
        "items": {
            k: dict(v, utc_timestamp=0.0)
            for k, v in manifest["items"].items()
        },
    }
    assert content_digest(relocated) == content_digest(manifest)

    tampered = {
        "hash_function": manifest["hash_function"],
        "items": {
            k: dict(v, hash="0" * 32) for k, v in manifest["items"].items()
        },
    }
    assert content_digest(tampered) != content_digest(manifest)


def test_subject_matches():
    from dtoolcore.identity import subject_matches

    assert subject_matches(ORCID, "https://orcid.org", "0000-0002-1825-0097")
    assert subject_matches(ORCID, "https://orcid.org/", "0000-0002-1825-0097")
    assert subject_matches(ORCID, "https://dserver.example.org", ORCID)
    assert not subject_matches(
        ORCID, "https://orcid.org", "0000-0001-5109-3700")
    assert not subject_matches(
        ORCID, "https://evil.example.org", "0000-0002-1825-0097")
    assert not subject_matches(ORCID, "https://orcid.org", "")


def test_verify_creator_needs_confirmation_and_plugin(tmp_uri_fixture, monkeypatch):  # NOQA
    import dtoolcore
    from dtoolcore.identity import (
        IdentityVerificationError,
        NoIdentityVerifierError,
    )

    dataset = _frozen_dataset(tmp_uri_fixture)
    with pytest.raises(IdentityVerificationError):
        dataset.verify_creator()

    dataset.put_creator("orcid", ORCID)
    with pytest.raises(IdentityVerificationError):
        dataset.verify_creator()

    dataset.put_creator_confirmation(
        "https://orcid.org", TOKEN, 1765486400.0)

    monkeypatch.setattr(dtoolcore.identity, "_verifiers", lambda: [])
    with pytest.raises(NoIdentityVerifierError):
        dataset.verify_creator()

    calls = []

    class Verifier:
        def handles(self, issuer):
            return issuer == "https://orcid.org"

        def verify(self, token, nonce, expected_id, issuer, keys=None):
            calls.append((token, nonce, expected_id, issuer, keys))
            return {"sub": "0000-0002-1825-0097"}

    monkeypatch.setattr(dtoolcore.identity, "_verifiers", lambda: [Verifier()])
    assert dataset.verify_creator(keys={"keys": []}) \
        == {"sub": "0000-0002-1825-0097"}
    assert calls == [(
        TOKEN, dataset.creator_confirmation_nonce(), ORCID,
        "https://orcid.org", {"keys": []})]
