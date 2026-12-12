# Hybrid Bibliographic and Citation Query Engine

A Python project exploring how bibliographic records and citation relationships can be queried together using relational and semantic data models. Developed as a collaborative university coursework project, it combines SQLite with Blazegraph through a shared query interface.

## Approach

Bibliographic metadata is imported from JSON into SQLite, while citation records from a CSV file are represented as RDF triples and uploaded to Blazegraph. The Python implementation defines data models, upload handlers and query handlers for both systems.

`BasicQueryEngine` provides access to bibliographic and citation records. `FullQueryEngine` extends this approach by resolving publication identifiers across the two data sources, allowing citation queries to incorporate information about publications, authors and venues.

## Supported queries

- Retrieve publications by identifier, title, author, venue or publication date.
- Retrieve citation records and filter them by creation date or citation timespan.
- Retrieve author and journal self-citations using the flags supplied in the citation data.
- Explore self-citations by author or journal name, and retrieve citations or references associated with publication titles and time constraints.

## Repository structure

| File | Description |
| --- | --- |
| `impl1.py` | Data models, database handlers and query engines |
| `project_test.py` | Script demonstrating data ingestion and example queries |
| `dh_metadata.json` | Bibliographic metadata used in the project |
| `dh_citations.csv` | Citation records used in the project |
| `requirements.txt` | Python package dependencies |
| `.gitignore` | Excludes generated database files and other local artifacts |

## Running the project

Prerequisites: Python 3 and a running Blazegraph instance with an accessible SPARQL endpoint that accepts queries and updates. SQLite is available through Python's standard library.

From the repository directory, install the Python dependencies:

```bash
python -m pip install -r requirements.txt
```

In `project_test.py`, replace the original local-network value of `blazegraph_url` with the endpoint for your own Blazegraph instance, for example:

```python
blazegraph_url = "http://localhost:9999/blazegraph/sparql"
```

Use a dedicated Blazegraph instance or namespace for the example data. The script imports records into both databases before running its example queries. With the two input files in the repository directory, run:

```bash
python project_test.py
```

The SQLite database (`relational.db`) is created locally. The script prints query results and record counts; it is an example workflow rather than an automated test suite.

## Scope and limitations

This repository preserves the implementation submitted for the course. The README has been revised for portfolio presentation. Running the project requires a properly configured Blazegraph instance. Some citation filters operate on results retrieved from Blazegraph using pandas; the original timespan parser accepts whole-year duration strings such as `P5Y`.

## Interactive Extension

The original query engine was later extended into the [Bibliographic & Citation Explorer](https://github.com/shabnam-kishanifarahani/bibliographic-citation-explorer), introducing an interactive interface for bibliographic search, citation network exploration, self-citation analysis and data visualization.

[Explore the Interactive Website](https://shabnam-kishanifarahani.github.io/bibliographic-citation-explorer/)
