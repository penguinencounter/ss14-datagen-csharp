## bundle file format

```json
{
    "schema": 2,
    "name": "string: name of bundle",
    "date": "number: last-updated timestamp (utc)",
    "commit": "string: commit hash built from",

    "client": "string: relative path of .json.gz",
    "server": "string: relative path of .json.gz",
    "merged": "string: relative path of .json.gz",
    "locales": "string: relative path of .json.gz",

    "client_yaml": "string: relative path of .yml.gz",
    "server_yaml": "string: relative path of .yml.gz"
}
```