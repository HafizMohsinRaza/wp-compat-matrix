# WP Compat Matrix

Which sites would lose support if a plugin raised its minimum WordPress or PHP version? Compare two sets of requirements against one CSV inventory. Separate **newly affected sites** from sites that were already below the minimum.

Run locally with Python 3.10 or later. No packages, WordPress login or network access required.

## Try four fictional sites

Download [wp_matrix.py](wp_matrix.py) and run the following from the same directory. Each version pair lists WordPress first, then PHP.

```sh
python wp_matrix.py --demo --current 6.2 8.0 --proposed 6.5 8.2
```

```text
LOST 1  BELOW 1  GAINED 0  KEPT 2
KEPT   store  Meets proposed minimums
LOST   journal  WordPress 6.4 < 6.5, PHP 8.1 < 8.2
BELOW  archive  WordPress 5.9 < 6.5, PHP 7.4 < 8.2
KEPT   docs  Meets proposed minimums
```

Only **journal** loses support in this change. Upgrading PHP alone would still leave it below the proposed WordPress minimum. The archive site already needed attention before the change.

## Check an inventory

Save a UTF-8 file named `sites.csv`. Use unique aliases in place of customer names or domains. Keep inventories and generated reports out of public repositories and logs.

```csv
site,wordpress,php
store,6.6,8.2
journal,6.4,8.1
archive,5.9,7.4
docs,6.10,8.3
```

```sh
python wp_matrix.py --csv sites.csv --current 6.2 8.0 --proposed 6.5 8.2 --json --fail-on-loss > matrix.json
```

The JSON includes both sets of requirements, counts and each site's unmet requirements before and after the change. The example writes the full report and exits with status **1** because journal loses support.

| Status | Meets current minimums | Meets proposed minimums |
| --- | --- | --- |
| Lost | Yes | No |
| Below | No | No |
| Gained | No | Yes |
| Kept | Yes | Yes |

By default a valid comparison exits with **0**. Add `--fail-on-loss` to block a release only when at least one site moves from supported to unsupported. Invalid input exits with **2** and prints a diagnostic to standard error.

## Scope and tests

Use numeric versions with two or three components. For example, `6.10` is newer than `6.9`, and `8.2` equals `8.2.0`. Pre-release labels, missing values and duplicate site aliases are rejected. The tool compares the minimums you supply. Test actual plugin behavior on a staging site before deployment.

Run `python -m unittest -v` from the repository root. Tests use only synthetic data.

## License

[MIT](LICENSE)
