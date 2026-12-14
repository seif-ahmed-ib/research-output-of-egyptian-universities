"""Read-only analytics over the Atlas release indexes."""
from collections import Counter, defaultdict
from itertools import combinations
from statistics import median

DIMENSIONS = ("university", "group", "topic", "country", "type", "source")
METRICS = ("works", "citations", "median", "international", "percent")


class Research:
    def labels(self, dimension):
        if dimension == "university":
            return {key: row["name_en"] for key, row in self.universities.items()}
        if dimension == "group":
            return {row["university_group"]: row["university_group"] for row in self.universities.values()}
        values = {"topic": self.topic_counts, "country": [r["label"] for r in self.charts["countries"]],
                  "type": self.types, "source": self.sources}[dimension]
        return {value: value.replace("_", " ") for value in values}

    def dimensions(self, key, dimension):
        ids = self.university_links.get(key, ())
        if dimension == "university":
            return ids
        if dimension == "group":
            return {self.universities[u]["university_group"] for u in ids}
        if dimension == "topic":
            return self.topics.get(key, ())
        if dimension == "country":
            return self.countries.get(key, ())
        return (self.works[key]["work_type" if dimension == "type" else "source_presence"],)

    def metrics(self, keys):
        cited = [self.works[key]["citation_count"] for key in keys if self.works[key]["citation_count"] is not None]
        international = sum(key in self.countries for key in keys)
        return dict(works=len(keys), citations=sum(cited) if cited else None, median=median(cited) if cited else None,
                    measured=len(cited), international=international, percent=100 * international / len(keys) if keys else None)

    def members(self, ids):
        keys = ids.split(",")
        if not 2 <= len(keys) <= 5 or len(set(keys)) != len(keys) or any(k not in self.universities for k in keys):
            raise ValueError("Select 2–5 different universities.")
        return keys

    def compare(self, ids):
        keys = self.members(ids)
        result = []
        for key in keys:
            works = self.university_works.get(key, set())
            breakdown = {d: Counter(v for w in works for v in self.dimensions(w, d)).most_common(8)
                         for d in ("topic", "type", "source")}
            result.append(dict(self.universities[key], metrics=self.metrics(works), terms=self.terms[key][:8], breakdown=breakdown))
        return dict(universities=result, shared=[dict(a=a,b=b,count=len(self.university_works[a] & self.university_works[b]))
                                                for a,b in combinations(keys, 2)])

    def network(self, limit, minimum, group, focus):
        counts = Counter(pair for ids in self.university_links.values() for pair in combinations(sorted(ids), 2))
        allowed = {k for k, r in self.universities.items() if not group or r["university_group"] == group}
        if focus and focus not in allowed:
            return dict(nodes=[], edges=[])
        if focus:
            weights = {b if a == focus else a: n for (a,b),n in counts.items() if focus in (a,b) and n >= minimum}
            nodes = [focus] + sorted(allowed & weights.keys(), key=lambda k: (-weights[k], k))[:limit-1]
        else:
            nodes = sorted(allowed, key=lambda k: (-self.universities[k]["works"], k))[:limit]
        selected = set(nodes)
        return dict(nodes=[self.universities[k] for k in nodes],
                    edges=[dict(a=a,b=b,count=n) for (a,b),n in sorted(counts.items()) if n >= minimum
                           and a in selected and b in selected and (not focus or focus in (a,b))])

    def analyze(self, dimension, metric, filters, limit, ascending):
        if (dimension == "country" or "country" in filters) and metric in ("international", "percent"):
            raise ValueError("Country groups already contain only internationally linked works.")
        groups = defaultdict(set)
        for key in self.works:
            if all(value in self.dimensions(key, field) for field,value in filters.items()):
                for value in self.dimensions(key, dimension):
                    groups[value].add(key)
        labels = self.labels(dimension)
        rows = [dict(key=k, label=labels.get(k,k), **self.metrics(v)) for k,v in groups.items()]
        rows.sort(key=lambda r: (r[metric] is None, (r[metric] or 0)*(1 if ascending else -1), r["label"]))
        return rows[:limit]

    def research_records(self, filters, page, pair="", group=None):
        subset = set.intersection(*(self.university_works[k] for k in self.members(pair))) if pair else None
        keys = [k for k in self.order["recent"] if (subset is None or k in subset)
                and all(v in self.dimensions(k,d) for d,v in filters.items())
                and (group is None or group[1] in self.dimensions(k, group[0]))]
        return dict(total=len(keys), items=[self.works[k] for k in keys[(page-1)*20:page*20]])

    def prepared(self):
        return {label: next((k for k,w in self.works.items() if test(k,w)), None) for label,test in (
            ("Merged publication", lambda k,w: w["source_presence"] == "both"),
            ("Publication without DOI", lambda k,w: not w["doi"]),
            ("Multiple universities", lambda k,w: len(self.university_links.get(k,())) >= 3))}

    def journey(self, key, step):
        traced = self.trace(key)
        if traced is None:
            return None
        records = traced["records"]
        refs = {row["raw_ref"] for row in records}
        ids = {(row["source"], row["source_id"]) for row in records}
        stages = [
            ("Raw source", "manifest", "Registered raw pointers and the source record selected for this work."),
            ("Extraction", "reshape", "Source-specific extraction flattens authorships and affiliations."),
            ("Cleaning", "duplicates", "Recorded field changes and surviving cleaned source rows."),
            ("Text and dates", "abstract", "Saved reconstructed abstract and final date precision."),
            ("Integration", "integration", "Normalized DOI joins sources when present. The saved record identifies source precedence."),
            ("Transformation", "topics", "The tidy tables link each distinct work to universities, partner codes and keyword tags."),
            ("Validation", "balance", "Release-level checks plus this record's independently displayed relationship keys."),
            ("Publishing", "balance", "The final published record and its original pointers."),
        ]
        title, code, explanation = stages[step]
        publication = traced["publication"]
        if step == 0:
            evidence = {"pointers": list(refs), "record": self.raw(key, 0) if records else None}
        elif step in (1, 2, 3, 4):
            names = {1: ("openalex_works","crossref_works"), 2: ("cleaned_openalex_works","cleaned_crossref_works"),
                     3: ("reconstructed_abstracts",), 4: ("integrated_works",)}[step]
            evidence = {name: [r for r in self.evidence_rows("data/interim/"+name+".csv")
                             if r.get("raw_ref") in refs or r.get("work_id")==key or
                             (step in (2,3) and (r.get("source"),r.get("source_id")) in ids)][:12] for name in names}
            if step == 2:
                evidence["changes"] = [r["changes"] for r in records]
            if step == 3:
                evidence["published_date"] = publication["publication_date"]
                evidence["precision"] = publication["date_precision"]
        elif step == 5:
            evidence = {k: publication[k] for k in ("universities","countries","keyword_topics")}
        elif step == 6:
            evidence = {"release_checks": self.validation, "work_id": key,
                        "university_keys": sorted(self.university_links.get(key,()))}
        else:
            evidence = publication
        return dict(title=title, explanation=explanation, excerpt=self.excerpt(code), evidence=evidence)
