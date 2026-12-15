from collections.abc import Mapping


class ArchivedImageMap(Mapping):
    def __init__(self, rows, decode):
        self.rows, self.decode, self.available = {}, decode, {}
        for row in rows:
            self.rows.setdefault(row.url, []).append(row)

    def __len__(self):
        return sum(1 for _ in self)

    def __iter__(self):
        return (url for url in self.rows if url in self)

    def __contains__(self, url):
        if url not in self.rows:
            return False
        if url not in self.available:
            try:
                self[url]
            except KeyError:
                return False
        return self.available[url]

    def items(self):
        for url in self.rows:
            try:
                value = self[url]
            except KeyError:
                continue
            yield url, value

    def __getitem__(self, url):
        rows = self.rows[url]
        try:
            values = self.decode(rows)
            self.available[url] = url in values
            return values[url]
        finally:
            for row in rows:
                vars(row).pop("content", None)
