CHANGELOG
=========

This project uses `semantic versioning <http://semver.org/>`_.
This change log uses principles from `keep a changelog <http://keepachangelog.com/>`_.


[Unreleased]
------------


Added
^^^^^

- Signatures (``dtoolcore.signature``): someone who proved who they are,
  e.g. the holder of an ORCID iD, can vouch for a frozen dataset. A signature
  is a write-once record next to the dataset (``.dtool/signatures/`` on
  disk) holding a statement (role, UUID and content digest of the dataset,
  identity of the signer) and a token signed by an identity provider or a
  server. ``DataSet.signature_statement``, ``put_signature``,
  ``list_signature_names``, ``get_signature``, ``verify_signature`` and
  ``verified_signatures`` work with them; any number of signatures can be
  added, and they are copied with the dataset. Signing changes nothing else:
  the administrative metadata of a frozen dataset is not rewritten, and the
  README may still change afterwards (verification reports whether it did).
- ``SignedDataSet``: a ``DataSet`` that can only be loaded if at least one of
  its signatures is valid. It is the result of verification, not a type
  recorded in storage: signed datasets remain readable as ``DataSet``.
- Verifying the token of a signature is delegated to a plugin of the new
  ``dtool.signature_verifiers`` entry point group (e.g. dtool-identity-oidc),
  so that dtoolcore stays free of dependencies.
- ``ProtoDataSet.put_creator``: name the identity of the creator
  (``creator_scheme``, ``creator_id``, e.g. an ORCID iD) in the
  administrative metadata before freezing; ``creator`` returns it.
- Storage brokers: ``get_signature_key``, ``list_signature_names``,
  ``get_signature`` and ``put_signature``. A storage broker that does not
  implement the first two holds no signatures.


Changed
^^^^^^^


Deprecated
^^^^^^^^^^


Removed
^^^^^^^


Fixed
^^^^^


Security
^^^^^^^^


[3.20.0] - 2026-11-23
---------------------


Added
^^^^^

- ``freeze_with_manifest`` method on ``ProtoDataSet`` class for converting a
  proto-dataset to a frozen dataset using a pre-computed manifest with
  client-provided hashes. Validates that README and all manifest items exist
  in storage before freezing. Useful for server applications that trust
  client-computed hashes.
- ``ProtoDataSet.freeze`` and ``freeze_with_manifest`` return the frozen
  ``DataSet`` (previously ``None``)
- ``DtoolCoreFrozenDataSetError`` (a ``DtoolCoreTypeError``)
- ``ruff`` linting (replacing ``flake8``), configured in ``pyproject.toml``,
  with a ``.pre-commit-config.yaml`` and a ``lint`` optional-dependency group
- Windows CI job (``windows-latest``, Python 3.14)
- Test with Python 3.14 in CI workflow

Changed
^^^^^^^

- Build system changed from ``setuptools`` to ``hatchling`` with
  ``hatch-vcs``; the version is still derived from git tags
- Migrated deprecated ``datetime.utcnow()`` / ``datetime.utcfromtimestamp()``
  to timezone-aware equivalents; ``utils.timestamp()`` now treats naive
  datetimes as UTC and accepts timezone-aware datetimes
- ``utils.write_config_value_to_file`` now sets config-file permissions to
  ``0o600`` as documented (previously ``0o700``)

Deprecated
^^^^^^^^^^


Removed
^^^^^^^

- Python 2 import shims (``urlparse`` and ``importlib_metadata`` fallbacks)
- Redundant ``requirements.txt``; ``tox.ini`` no longer references it
- Support for Python 3.9 (end of life); ``requires-python`` is now ``>=3.10``
- Stale ``.travis.yml`` and ``appveyor.yml`` CI configurations
- Dropped support for Python 3.7 and 3.8 in CI workflow. ``importlib.metadata``
  (used for storage broker entry-point discovery) is only available in the
  standard library from Python 3.8 onwards, and ``actions/setup-python`` no
  longer provides 3.7/3.8 builds on ``ubuntu-latest``

Fixed
^^^^^

- A ``ProtoDataSet`` object could still add items, overwrite the README,
  add item metadata and be frozen again after it had been frozen, which
  rewrote the manifest of a frozen dataset (#38). These now raise
  ``DtoolCoreFrozenDataSetError``; ``freeze`` and ``freeze_with_manifest``
  also check the admin metadata in storage, which catches a dataset frozen
  by another object or process. Annotations and tags remain mutable
- ``ProtoDataSet.freeze_with_manifest`` now rejects manifests that are
  inconsistent with the proto dataset: a ``hash_function`` that is missing or
  differs from the storage broker's, items without ``relpath`` or whose
  identifier is not derived from their ``relpath``, and items present in
  storage but absent from the manifest (previously not checked at all for an
  empty manifest). Item content is still never read.
- ``ProtoDataSet.freeze`` and ``freeze_with_manifest`` failed with "Overlay
  keys must be dataset identifiers" when item metadata was added to only
  some items, after the manifest had already been written. Items without
  metadata for an overlay now get ``None``, and overlays are generated and
  validated before anything is written, so a failing freeze leaves the
  proto dataset untouched
- ``update_readme`` named README backups using local time interpreted as UTC,
  offsetting the backup timestamp by the local UTC offset
- Item metadata keys containing dots (e.g. ``my.key``) were read back by
  ``DiskStorageBroker.get_item_metadata`` with only the part after the last
  dot, silently renaming the resulting overlay
- ``ProtoDataSet.add_item_metadata`` now validates the key with
  ``name_is_valid`` and raises ``DtoolCoreInvalidNameError`` immediately;
  previously invalid keys failed during ``freeze`` after the manifest had
  been written
- ``utils.name_is_valid`` now rejects names consisting only of dots (``.``,
  ``..``), which referred to the current or parent directory for datasets,
  tags, annotations and overlays on disk
- ``raise(Error())`` rewritten to ``raise Error()`` throughout (statement, not
  call), resolving the corresponding lint warnings
- On Windows, ``file://C:/path`` URIs (drive letter parsed as the network
  location) silently resolved to ``/path`` on the drive of the current
  working directory; they are now normalised to ``file:///C:/path``
- ``DiskStorageBroker`` now reads and writes text (README, metadata) as UTF-8
  instead of the locale encoding, which broke non-ASCII READMEs on Windows.
  Files that are not valid UTF-8 are read using the locale encoding, so
  datasets written by older versions on Windows remain readable
- ``DiskStorageBroker`` now writes text with ``\n`` line endings on all
  platforms (previously ``\r\n`` on Windows), and converts ``\r\n`` in the
  content to ``\n``, so datasets are byte-identical across platforms
- ``utils.windows_to_unix_path`` and ``utils.unix_to_windows_path`` raised
  ``IndexError`` on Windows for two-character paths starting with ``/``

Security
^^^^^^^^


[3.19.0] - 2024-12-16
---------------------


Added
^^^^^

- ``delete_annotation`` method on ``Dataset`` class
- Test with Python 3.13 in CI workflow

Changed
^^^^^^^

- public ``admin_metadata`` property exposes private ``_admin_metadata`` attribute of ``Dataset``
- ``pkg_resources`` has been deprecated with Python 3.12. Replaced use of ``pkg_resources.iter_entry_points`` with ``importlib.metadata.entry_points`` for >= Python 3.8

Deprecated
^^^^^^^^^^


Removed
^^^^^^^


Fixed
^^^^^


Security
^^^^^^^^


[3.18.3] - 2024-06-24
---------------------


Added
^^^^^

- github CI test workflow
- publication workflow
- dynamic versioning
- dtool icon

Changed
^^^^^^^

- updated badges in ``README.rst``
- replaced ``setup.py`` with ``pyproject.toml``


Fixed
^^^^^

- Copy tags when copying dataset.
- Test against set of tags in unit tests, not against order of tags
- Test timestamp conversion against fixed UTC time in unit tests, not local time
- Made unit tests Python 3.12-compatible


[3.18.2] - 2022-03-20
---------------------

Fixed
^^^^^

- Improve handling of Windows paths with drive letters where the
  dataset is located in a drive different to that of the working
  directory, see https://github.com/jic-dtool/dtoolcore/pull/23


[3.18.1] - 2021-09-27
---------------------

Fixed
^^^^^

- Fixed defect where "frozen_at" administrative metadata changed when a dataset
  was being copied (in the destination dataset).
  Many thanks to `Johannes L. Hörmann <https://github.com/jotelha>`_
  and `Lars Pastewka <https://github.com/pastewka>`_ for bug reports,
  design discussions and code contributions.
  See:
  https://github.com/jic-dtool/dtoolcore/issues/20


[3.18.0] - 2020-11-19
---------------------

Added
^^^^^

- ``dtoolcore.iter_datasets_in_base_uri`` helper function
- ``dtoolcore.iter_proto_datasets_in_base_uri`` helper function


[3.17.0] - 2020-03-19
---------------------

Added support for tags.

Added
^^^^^

- Added ``dtoolcore._BaseDataSet.put_tag()`` method
- Added ``dtoolcore._BaseDataSet.delete_tag()`` method
- Added ``dtoolcore._BaseDataSet.list_tags()`` method
- Added ``dtoolcore.storagebroker.BaseStorageBroker.delete_key()`` method
- Added ``dtoolcore.storagebroker.BaseStorageBroker.get_tag_key()`` method
- Added ``dtoolcore.storagebroker.BaseStorageBroker.list_tags()`` method
- Added ``dtoolcore.storagebroker.BaseStorageBroker.put_tag()`` method
- Added ``dtoolcore.storagebroker.BaseStorageBroker.delete_tag()`` method
- Added ``dtoolcore.storagebroker.DiskStorageBroker.delete_key()`` method
- Added ``dtoolcore.storagebroker.DiskStorageBroker.get_tag_key()`` method
- Added ``dtoolcore.storagebroker.DiskStorageBroker.list_tags()`` method


[3.16.3] - 2020-02-28
---------------------

Fixed
^^^^^

- Fixed several defects in how URIs were parsed and generated on Windows.


[3.16.2] - 2020-02-05
---------------------

Fixed
^^^^^

- Actually fixed defect where using ``DTOOL_NUM_PROCESSES`` > 1 resulted in a
  cPickle.PicklingError on some storage brokers. Multiprocessing is now only
  used if the storage broker supports it.


[3.16.1] - 2020-02-05
---------------------

Fixed
^^^^^

- Fixed defect where using ``DTOOL_NUM_PROCESSES`` > 1 resulted in
  a cPickle.PicklingError on some storage brokers. Multiprocessing
  is now only used if the storage broker supports it.


[3.16.0] - 2020-02-03
---------------------

Added
^^^^^

- dtoolcore.DataSetCreator.put_readme() method
- dtoolcore.DataSetCreator.put_annotation() method


[3.15.0] - 2020-01-31
---------------------

Release with utilities to make it easier to create datasets using the Python API.

Added
^^^^^

- dtoolcore.create_proto_dataset() helper function
- dtoolcore.create_derived_proto_dataset() helper function
- dtoolcore.DataSetCreator helper context manager class
- dtoolcore.DerivedDataSetCreator helper context manager class

Fixed
^^^^^

- Made dtoolcore.DiskStorageBroker.put_item more Windows compatible
- Made dtoolcore.DiskStorageBroker.get_item_abspath more Windows compatible


[3.14.0] - 2020-01-21
---------------------

Added
^^^^^

- Ability to use multiple processes (cores) to generate item properties for
  manifest files in parallel.  Set the environment variable
  ``DTOOL_NUM_PROCESSES`` to specify the number of processes to use.

Fixed
^^^^^

- Included .dtool/annotations directory in DiskStorageBroker self description file


[3.13.0] - 2019-10-25
---------------------

This release introduces the concept of annotations. Annotations are per dataset
metadata. The difference between annotations and the existing README
descriptive metadata is that the former is easier to interact with
programmatically.

Added
^^^^^

- Added ``dtoolcore._BaseDataSet.put_annotation`` method
- Added ``dtoolcore._BaseDataSet.get_annotation`` method
- Added ``dtoolcore._BaseDataSet.list_annotation_names`` method
- Added ``dtoolcore.DtoolCoreKeyError`` class
- Added ``dtoolcore.DtoolCoreValueError`` class
- Added name validation to ``_BaseDataSet.put_overlay`` method


Fixed
^^^^^

- Made DiskStorageBroker.put_text more robust in cases of missing parent
  directories


[3.12.0] - 2019-08-06
---------------------

Added
^^^^^

- Added support for host name in file URI.


[3.11.0] - 2019-07-12
---------------------

Added
^^^^^

- Added more debug logging


[3.10.0] - 2019-04-25
---------------------

Added
^^^^^

- ``dtoolcore._BaseDataSet.base_uri`` property
- ``dtoolcore.storagebroker.BaseStorageBroker.generate_base_uri`` method
- ``dtoolcore.utils.DEFAULT_CACHE_PATH`` global helper variable


[3.9.0] - 2019-04-10
--------------------

Helper functions for making it easier to update the dtool config file.

Added
^^^^^

- dtoolcore.utils.get_config_value_from_file
- dtoolcore.utils.write_config_value_to_file


[3.8.0] - 2018-11-13
--------------------

Added
^^^^^

- Support for Windows!   :)


[3.7.0] - 2018-09-07
--------------------

Added
^^^^^

- ``dtoolcore.filehasher.hashsum_digest`` helper function
- ``dtoolcore.filehasher.md5sum_digest`` helper function


Changed
^^^^^^^

- Improved name from ``dtoolcore.filehasher.hashsum`` to
  ``dtoolcore.filehasher.hashsum_hexdigest``


[3.6.0] - 2018-08-03
--------------------

Added
^^^^^

- Added ``update_name`` method to ``DataSet`` class (previously only available
  on ``ProtoDataSet`` class)


[3.5.0] - 2018-07-31
--------------------

Added
^^^^^

- ``dtoolcore.generate_admin_metadata`` function raises
  ``dtoolcore.DtoolCoreInvalidNameError`` if invalid name is provided
- ``dtoolcore.utils.name_is_valid`` utility function for checking sanity of
  dataset names


[3.4.1] - 2018-07-26
--------------------

Fixed
^^^^^

- Stop ``copy_resume`` function calculating hashes unnecessarily


[3.4.0] - 2018-07-24
--------------------

Added
^^^^^

- Added ``dtoolcore.storagebroker.BaseStorageBroker``
- Added logging to the reusable ``BaseStorageBroker`` methods
- ``get_text`` new method on ``BaseStorageBroker`` class
- ``put_text`` new method on ``BaseStorageBroker`` class
- ``get_admin_metadata_key`` new method on ``BaseStorageBroker`` class
- ``get_readme_key`` new method on ``BaseStorageBroker`` class
- ``get_manifest_key`` new method on ``BaseStorageBroker`` class
- ``get_overlay_key`` new method on ``BaseStorageBroker`` class
- ``get_structure_key`` new method on ``BaseStorageBroker`` class
- ``get_dtool_readme_key`` new method on ``BaseStorageBroker`` class
- ``get_size_in_bytes`` new method on ``BaseStorageBroker`` class
- ``get_utc_timestamp`` new method on ``BaseStorageBroker`` class
- ``get_hash`` new method on ``BaseStorageBroker`` class
- ``get_relpath`` new method on ``BaseStorageBroker`` class
- ``update_readme`` new method on ``BaseStorageBroker`` class
- ``DataSet.put_readme`` method that can be used to update descriptive metadata
   in (frozen) dataset README whilst keeping a copy of the historical README
   content
- Add ``storage_broker_version`` key to structure parameters


[3.3.1] - 2018-07-10
--------------------

Fixed
^^^^^

- Default config file now set in ``dtoolcore.utils.get_config_value`` if not provided in caller 



[3.3.0] - 2018-06-06
--------------------

Added
^^^^^

- Added rogue content validation check to DiskStorageBroker.pre_freeze hook


[3.2.0] - 2018-05-18
--------------------

Added
^^^^^

- Add "created_at" key to the administrative metadata

Fixed
^^^^^

- Fixed timestamp defect in DiskStoragBroker


[3.1.0] - 2018-02-05
--------------------

Added
^^^^^

- Add ``dtoolcore.copy_resume`` function


[3.0.0] - 2018-01-18
--------------------

This release starts making more use of URIs in the core API. It also adds more
metadata to describe the structure of the dataset and fixes a defect in how
timestamps were handled on Windows.

Added
^^^^^

* Helper functions ``sanitise_uri`` and ``generous_parse_uri`` to handle URIs
  that consist only of relative paths (added to ``dtoolcore.utils``).
* Writing of ``.dtool/structure.json`` file to the DiskStorageBroker; a file
  for describing the structure of the dtool dataset in a computer readable format
* Writing of ``.dtool/README.txt`` file to the DiskStorageBroker; a file
  for describing the structure of the dtool dataset in a human readable format
* Helper function ``timestamp`` for calculating the Unix timestamp from a
  Python datetime object

Changed
^^^^^^^

* Functions that previously took ``prefix`` and ``storage`` arguments now take
  ``base_uri`` instead. These URIs are sanitised so that relative paths work.
  Most notably ``generate_proto_dataset`` and ``copy``.


Fixed
^^^^^

* Removed the historical ``dtool_readme`` key/value pair from the
  administrative metadata (in the .dtool/dtool file)


[2.9.3] - 2017-12-14
--------------------

Fixed
^^^^^

- Made ``.dtool/manifest.json`` content created by DiskStorageBroker human
  readable by adding new lines and indentation to the JSON formatting.


[2.9.2] - 2017-12-06
--------------------

Fixed
^^^^^

- Made the DiskStorageBroker.list_overlay_names method more robust. It no
  longer falls over if the ``.dtool/overlays`` directory has been lost, i.e. by
  cloning a dataset with no overlays from a Git repository.


[2.9.1] - 2017-12-03
--------------------

Fixed
^^^^^

- Fixed defect where an incorrect URI would get set on the dataset when using
  ``DataSet.from_path`` class method on a relative path


[2.9.0] - 2017-10-23
--------------------

Added
^^^^^

- ``pre_freeze_hoook`` to the stroage broker interface called at the beginning
  of ``ProtoDataSet.freeze`` method.

Fixed
^^^^^

- Made the ``DiskStorageBroker.create_structure`` method more robust


[2.8.3] - 2017-10-09
--------------------

Fixed
^^^^^

- Made ``DiskStorageBroker.list_dataset_uris`` class method more robust


[2.8.2] - 2017-10-04
--------------------

Fixed
^^^^^

- Progress bar now shows information on individual items being processed


[2.8.1] - 2017-09-25
--------------------

Fixed
^^^^^

- Fixed bug where copy creates an intermediate proto dataset that self
  identifies as a frozen dataset.
- Fixed potential bug where a copy could convert a proto dataset to
  a dataset before all its overlays had been copied over
- Fixed type of "frozen_at" time stamp in admin metadata: from string to float


[2.8.0] - 2017-09-19
--------------------

Added
^^^^^

- ``dtoolcore.DataSet.generate_manifest`` method
- ``dtoolcore.ProtoDataSet.generate_manifest`` method



[2.7.0] - 2017-09-15
--------------------

Added
^^^^^

- ``dtoolcore.storagebroker.DiskStorageBroker.list_dataset_uris`` class method
- ``dtoolcore.ProtoDataSet.update_name`` method

Fixed
^^^^^

- Made the ``uri`` dataset property more robust


[2.6.0] - 2017-09-12
--------------------

Added
^^^^^

- Progress bar hook to ``dtoolcore.ProtoDataSet.freeze`` method
- Progress bar hook to ``dtoolcore.copy`` function
- Progress bar hook to ``dtoolcore.compare.diff_sizes`` function
- Progress bar hook to ``dtoolcore.compare.diff_content`` function


[2.5.0] - 2017-09-12
--------------------

Added
^^^^^

- ``dtoolcore.compare.diff_identifiers`` helper function
- ``dtoolcore.compare.diff_sizes`` helper function
- ``dtoolcore.compare.diff_content`` helper function


[2.4.0] - 2017-09-11
--------------------

Added
^^^^^

- ``dtoolcore.copy`` helper function
- ``dtoolcore._BaseDataSet.uri`` property
- ``dtoolcore.generate_proto_dataset`` helper function
- ``dtoolcore.DataSet.list_overlay_names`` method
- ``dtoolcore.storagebroker.DiskStorageBroker.list_overlay_names`` method


[2.3.0] - 2017-09-05
--------------------

Added
^^^^^

- ``dtoolcore.utils.get_config_value`` helper function
- Added ability to look up datasets on local disk without specifying
  the URI scheme, e.g. using ``/some/path`` as an alias for
  ``file:///some/path``


Changed
^^^^^^^

- URI parsing more robust
- URI for ``DiskStorageBackend`` changed from ``disk:/some/path`` to
  ``file:///some/path``


[2.2.0] - 2017-09-04
--------------------

Add helper functions to make it easier to work with iRODS hashes.
Make existing hash function names more explicit, i.e. indicate
that they are represented as hexdigests.

Added
^^^^^

- ``dtoolcore.utils.base64_to_hex`` helper function
- ``dtoolcore.filehasher.sha256sum_hexdigest`` helper function


Changed
^^^^^^^

- Renamed ``dtoolcore.filehasher.md5sum`` to ``md5sum_hexdigest`` 
- Renamed ``dtoolcore.filehasher.shasum`` to ``sha1sum_hexdigest`` 



[2.1.0] - 2017-09-01
--------------------

API for creating a ``ProtoDataSet`` now works both for local disk datasets and
datasets in the "cloud". It is now the responsibility of the client to generate
initial administrative metadata and an appropriate URI to initialise a
``ProtoDataSet``.

::

    >>> from dtoolcore import ProtoDataSet, generate_admin_metadata
    >>> from dtoolcore.storagebroker import DiskStorageBroker
    >>> name = "my_dataset"
    >>> admin_metadata = generate_admin_metadata(name)
    >>> uuid = admin_metadata["uuid"]
    >>> uri = DiskStorageBroker.generate_uri(name, uuid, "/tmp")
    >>> proto_dataset = ProtoDataSet(uri, admin_metadata, config=None)
    >>> proto_dataset.create()


Added
^^^^^

- ``generate_admin_metadata`` helper function
- ``DiskStorageBroker.generate_uri`` class method, used by client to generate
  URI for initialising ``ProtoDataSet`` class
- ``ProtoDataSet.create`` method to do some tasks previously carried out by
  ``ProtoDataSet.create_structure``


Changed
^^^^^^^

- ``ProtoDataSet.put_item`` now returns the handle assigned to the item.


Removed
^^^^^^^

- ``ProtoDataSet.create_structure`` and ``ProtoDataSet.new`` class methods,
  responsibility for generating initial admin metadata moved to client



[2.0.0] -  2017-08-30
---------------------

Completely new API to be able to work with data stored on disk as well as data
stored in the cloud or in other backends.

Previously the ``dtoolcore.DataSet`` could be used both for building up,
updating and reading a dataset. Now the ``dtoolcore.DataSet`` class can only be
used for reading a dataset and add overlays. To build up a dataset one has to
use the ``dtoolcore.ProtoDataSet`` class. It is no longer possible to update an
existing dataset.

The reading and writing of data is abstracted into the concept of a storage
broker. An example storage broker for working with data on disk is
``dtoolcore.storagebroker.DiskStorageBroker``.

The structure of the manifest has also been updated. Instead of storing data
items in a list called ``file_list`` they are stored in a dictionary called
``items``.

Added
^^^^^

Changed
^^^^^^^

- DataSet split into ProtoDataSet (for writing) and DataSet (for reading)
- Updated dataset item identifier from file content sha1sum to relative file
  path sha1sum
- Changed manifest item storage from list ("file_list") to dictionary ("items")
- Manifest item keys have changed from:
  - ``path`` to ``relpath``
  - ``size`` to ``size_in_bytes``
  - ``mtime`` to ``utc_timestamp``

Deprecated
^^^^^^^^^^


Removed
^^^^^^^

- Removed dependency on PyYAML


Fixed
^^^^^

Security
^^^^^^^^


[1.0.0] - 2017-05-09
--------------------

Changed
^^^^^^^

- Updated version number from 0.15.0 to 1.0.0


[0.15.0] - 2017-04-25
---------------------

Added
^^^^^

- ``dtoolcore.utils.getuser()`` function to make it more robust on windows

Fixed
^^^^^

- Issue when USERNAME not in environment on windows
- Issues with tests not working on windows


[0.14.0] - 2017-04-24
---------------------


Added
^^^^^

- Exposed previously private :func:`dtoolcore.filehasher.hashsum` function
  to enable clients to build their own md5sum/other hash algorithms to add
  as overlays to datasets
- ``ignore_prefixes`` parameter to Manifest initialisation


Changed
^^^^^^^

- ``DataSet.item_from_hash()`` now ``DataSet.item_from_identifier()``
- ``DataSet.item_path_from_hash()`` now ``DataSet.abspath_from_identifier()``
- ``DataSet.overlays`` property now ``DataSet.access_overlays()`` function
- Overlays now include information from manifest
- A dataset's manifest now ignores the ``.dtool`` directory and the dataset's readme


Removed
^^^^^^^

- ``mimetype`` from structural metadata stored in the manifest
  now clients will have to add this separately as an overlay if required
- Ability to use md5sum as the manifest hashing algorithm;
  now clients will have to add these separately as overlays if required
- :func:`dtoolcore.filehasher.md5sum` helper function


Fixed
^^^^^

- Empty .dtool/overlays directory no longer raises error when accessing
  overlays


[0.13.0] - 2017-03-14
---------------------

Initial port of core API functionality from dtool.
