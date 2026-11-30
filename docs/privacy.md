# Privacy and publication

## Three layers

1. **Data minimisation at collection.** Collectors do not read serial numbers, MAC or IP
   addresses, host names, user names, Wi-Fi names or UUIDs. Where a tool prints them (SMBIOS
   memory records, UDisks object paths, `iw link`, PipeWire node names) only allow-listed fields
   or numeric values are extracted. Names of Bluetooth and virtual input devices are withheld.
2. **Redaction at export.** `privacy.sanitize` removes keys such as `serial`, `mac`, `hostname`,
   `ssid`, `uuid`, `token` and replaces patterns in all strings: MAC, IPv4/IPv6, UUID, e-mail,
   home and media paths, MAC-based interface names, access tokens, private keys, labelled
   identifiers. In addition it replaces the **actual identifiers of the local machine** (host name,
   user name, machine ID, interface addresses, drive/USB/battery serials, saved connection names),
   which are read at export time and held in memory only.
3. **Fail-closed scan.** The export is rendered into a staging directory and scanned with the same
   patterns and identifier list. If anything matches, nothing is written to `reports/public/`
   and the command fails, naming the kind and location but not the value.

Public exports also leave out **usage history** of the examined unit: drive counters (power-on
hours, data written, unsafe shutdowns), Wi-Fi link readings (signal, bit rate, channel) and
suspend counts. These describe how a device was used, not how the hardware behaves; they remain
in the private data.

Identifiers are **removed, not hashed**: a hash of a serial number or MAC address is reversible by
enumeration.

Dotted version numbers (for example a firmware version `1.2.3.4`) look like IPv4 addresses. They
are exempt only when they come from a field whose name contains `version`. The export records the
exempted values in `evaluation-manifest.json` (`vetted_version_literals`), so that a later
`hweval privacy check` or portfolio build reaches the same verdict as the export.

**PDF files** cannot be scanned as text. A binary file in an export directory is accepted only
when the manifest next to it lists its SHA-256 checksum, i.e. when the export pipeline rendered
it from the same redacted document whose text formats passed the scan. Any other or altered
binary file is reported as `binary_file_not_allowed`.

## Publication states

| State | Meaning | Set by |
|---|---|---|
| `private` | default | – |
| `sanitized` | a redacted export passed the scan | `hweval report` |
| `approved_for_publication` | the owner approved this evaluation | `hweval privacy set-state` (asks) |
| `published` | the owner published it | `hweval privacy set-state` (asks) |

`reports/public/` is a **local** export directory. Being there is not an approval. The portfolio
build includes only approved or published evaluations; `--preview` includes the others and labels
every page as a local preview. Synthetic evaluations can never be approved and never appear in the
portfolio.

Nothing is uploaded, pushed, e-mailed or sent to any service by this software.

## Git

`reports/private/`, `reports/public/`, `portfolio/` output and `public-portfolio-index.json` are
git-ignored by default. Removing an ignore line is the owner's explicit publication step.

## Disclosure

`hweval disclosure set <evaluation> --acquisition … --restrictions … --conflicts … --relationship …`
records how a device was obtained. All fields default to `not_declared` and are printed as such in
reports; the software never guesses them.

## Limits of the redaction

Pattern-based redaction cannot recognise free text that identifies a person in other ways (for
example a device nickname typed into a note). Read an export before approving it; run
`hweval privacy check` after editing files by hand.
