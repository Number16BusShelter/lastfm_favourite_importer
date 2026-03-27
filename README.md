# Last.fm Loved Tracks Importer

Import tracks from a text file into your Last.fm **Loved Tracks**.

This project contains:

- `import_lastfm_loves.py` — imports loved tracks into Last.fm

## Requirements

- Python 3.9+
- `requests` library
- A Last.fm API key and shared secret
- A Last.fm account

## Input format for the importer

The Python importer expects one track per line in one of these forms:

```text
Artist - Track
Artist – Track
Artist | Track
Artist<TAB>Track
```

Recommended canonical format:

```text
Artist - Track
```

Example:

```text
The Weeknd - Blinding Lights
Linkin Park - Numb
Massive Attack - Teardrop
```

---

## Last.fm API setup

Create a Last.fm API application and get:

* `API Key`
* `Shared Secret`

Last.fm mobile auth uses:

* `username`
* `password`
* `api_key`
* `api_sig`

and must be called with **HTTPS + POST**.

Authenticated write methods such as `track.love` require:

* `artist`
* `track`
* `api_key`
* `api_sig`
* `sk` (session key)

and must also be sent via **HTTP POST**.

---

## Yandex Music export

A convenient way to export playlist tracks from Yandex Music Web is this gist:

[`https://gist.github.com/TheKing-OfTime/bb0f918a41a6c6990db8df929e0cabe3`](`https://gist.github.com/TheKing-OfTime/bb0f918a41a6c6990db8df929e0cabe3`)

Its TXT export format is:

```text
{index}\t{title}\t{artists}\t{duration}
```

Example:

```text
1    Numb    Linkin Park    00:03:07
2    Teardrop    Massive Attack    00:05:29
```

Since the Last.fm importer expects `Artist - Track`, convert the file first.

Here’s the updated section with an **inline one-liner** instead of a separate script:

---

## Convert Yandex export to importer format

Run:

```bash
awk -F'\t' '
function trim(s) { gsub(/^[ \t\r\n]+|[ \t\r\n]+$/, "", s); return s }
NF >= 3 {
  track = trim($2)
  artist = trim($3)
  if (track != "" && artist != "") {
    print artist " - " track
  }
}
' yandex_export.txt | sort -u > tracks.txt
```

### Example output

```text
Linkin Park - Numb
Massive Attack - Teardrop
```

## Usage

### Authenticate with username/password and import faivourites

```bash
python import_lastfm_loves.py tracks.txt \
  --api-key YOUR_API_KEY \
  --api-secret YOUR_SHARED_SECRET \
  --username YOUR_LASTFM_USERNAME \
  --password YOUR_LASTFM_PASSWORD
```

---

[1]: https://gist.github.com/TheKing-OfTime/bb0f918a41a6c6990db8df929e0cabe3?permalink_comment_id=6005779
[2]: https://www.last.fm/api/mobileauth
