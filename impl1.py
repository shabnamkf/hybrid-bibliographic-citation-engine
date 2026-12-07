import csv
import json
import re
import sqlite3
from urllib.parse import quote
import pandas as pd
from SPARQLWrapper import SPARQLWrapper, JSON, POST, URLENCODED
# DATA MODEL CLASSES

class IdentifiableEntity:
    def __init__(self):
        self.ids = []

    def getIds(self):
        return list(self.ids)


class BibliographicEntity(IdentifiableEntity):
    def __init__(self):
        super().__init__()
        self.title = ""
        self.authors = []
        self.publication_date = ""
        self.venue = ""

    def getTitle(self):
        return self.title

    def getAuthors(self):
        return list(self.authors)

    def getPublicationDate(self):
        return self.publication_date

    def getVenue(self):
        return self.venue


class Citation(IdentifiableEntity):
    def __init__(self):
        super().__init__()
        self.creation = ""
        self.timespan = ""
        self.citing_entity = BibliographicEntity()
        self.cited_entity = BibliographicEntity()

    def getCreation(self):
        return self.creation

    def getTimespan(self):
        return self.timespan

    def getCitingEntity(self):
        return self.citing_entity

    def getCitedEntity(self):
        return self.cited_entity


class AuthorSelfCitation(Citation):
    pass


class JournalSelfCitation(Citation):
    pass


# BASE HANDLER CLASSES

class Handler:
    def __init__(self):
        self.dbPathOrUrl = ""

    def getDbPathOrUrl(self):
        return self.dbPathOrUrl

    def setDbPathOrUrl(self, pathOrUrl):
        self.dbPathOrUrl = str(pathOrUrl)
        return True


class UploadHandler(Handler):
    def __init__(self):
        super().__init__()

    def pushDataToDb(self, path):
        raise NotImplementedError


class QueryHandler(Handler):
    def __init__(self):
        super().__init__()

    def getById(self, id):
        raise NotImplementedError


# RELATIONAL DATABASE HANDLERS
# JSON -> SQLite

class BibliographicEntityUploadHandler(UploadHandler):
    def __init__(self):
        super().__init__()

    def pushDataToDb(self, path):
        connection = sqlite3.connect(self.getDbPathOrUrl())

        connection.execute("""
        CREATE TABLE IF NOT EXISTS bibliographic_entity (
            internal_id TEXT PRIMARY KEY,
            title TEXT,
            authors TEXT,
            publication_date TEXT,
            venue TEXT
        )
        """)

        connection.execute("""
        CREATE TABLE IF NOT EXISTS bibliographic_entity_id (
            internal_id TEXT,
            entity_id TEXT,
            PRIMARY KEY (internal_id, entity_id)
        )
        """)

        with open(path, "r", encoding="utf-8") as file:
            json_data = json.load(file)

        for item in json_data:
            ids = item.get("id", [])
            if ids is None:
                ids = []

            if len(ids) > 0:
                internal_id = str(ids[0])
            else:
                internal_id = ""

            title = item.get("title", "")
            authors = item.get("author", [])
            publication_date = item.get("pub_date", "")
            venue = item.get("venue", "")

            if title is None:
                title = ""
            if authors is None:
                authors = []
            if publication_date is None:
                publication_date = ""
            if venue is None:
                venue = ""

            connection.execute("""
            INSERT OR REPLACE INTO bibliographic_entity
            (internal_id, title, authors, publication_date, venue)
            VALUES (?, ?, ?, ?, ?)
            """, (
                internal_id,
                str(title),
                json.dumps(authors),
                str(publication_date),
                str(venue)
            ))

            for one_id in ids:
                connection.execute("""
                INSERT OR REPLACE INTO bibliographic_entity_id
                (internal_id, entity_id)
                VALUES (?, ?)
                """, (internal_id, str(one_id)))

        connection.commit()
        connection.close()
        return True


class BibliographicEntityQueryHandler(QueryHandler):
    def __init__(self):
        super().__init__()

    def getById(self, id):
        connection = sqlite3.connect(self.getDbPathOrUrl())
        query = """
        SELECT b.internal_id, b.title, b.authors, b.publication_date, b.venue, i.entity_id
        FROM bibliographic_entity AS b
        LEFT JOIN bibliographic_entity_id AS i
        ON b.internal_id = i.internal_id
        WHERE b.internal_id = ? OR i.entity_id = ?
        """
        result = pd.read_sql_query(query, connection, params=(id, id))
        connection.close()
        return result

    def getAllBibliographicEntities(self):
        connection = sqlite3.connect(self.getDbPathOrUrl())
        query = """
        SELECT internal_id, title, authors, publication_date, venue
        FROM bibliographic_entity
        """
        result = pd.read_sql_query(query, connection)
        connection.close()
        return result

    def getBibliographicEntitiesWithTitle(self, title):
        connection = sqlite3.connect(self.getDbPathOrUrl())
        query = """
        SELECT internal_id, title, authors, publication_date, venue
        FROM bibliographic_entity
        WHERE title LIKE ?
        """
        result = pd.read_sql_query(query, connection, params=("%" + str(title) + "%",))
        connection.close()
        return result

    def getBibliographicEntitiesWithAuthor(self, author):
        connection = sqlite3.connect(self.getDbPathOrUrl())
        query = """
        SELECT internal_id, title, authors, publication_date, venue
        FROM bibliographic_entity
        WHERE authors LIKE ?
        """
        result = pd.read_sql_query(query, connection, params=("%" + str(author) + "%",))
        connection.close()
        return result

    def getBibliographicEntitiesWithinPublicationDate(self, start_date, end_date):
        connection = sqlite3.connect(self.getDbPathOrUrl())
        query = """
        SELECT internal_id, title, authors, publication_date, venue
        FROM bibliographic_entity
        WHERE 1 = 1
        """
        params = []

        if start_date is not None and str(start_date) != "":
            query += " AND publication_date >= ?"
            params.append(str(start_date))

        if end_date is not None and str(end_date) != "":
            query += " AND publication_date <= ?"
            params.append(str(end_date))

        result = pd.read_sql_query(query, connection, params=tuple(params))
        connection.close()
        return result

    def getBibliographicEntitiesWithVenue(self, venue):
        connection = sqlite3.connect(self.getDbPathOrUrl())
        query = """
        SELECT internal_id, title, authors, publication_date, venue
        FROM bibliographic_entity
        WHERE venue LIKE ?
        """
        result = pd.read_sql_query(query, connection, params=("%" + str(venue) + "%",))
        connection.close()
        return result


# GRAPH DATABASE HANDLERS
# CSV -> Blazegraph / SPARQL

class CitationUploadHandler(UploadHandler):
    def __init__(self):
        super().__init__()

    def _escape_literal(self, value):
        value = "" if value is None else str(value)
        return value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ").replace("\r", " ")

    def _citation_uri(self, citation_id):
        return "http://example.org/citation/" + quote(str(citation_id), safe="")

    def pushDataToDb(self, path):
        sparql = SPARQLWrapper(self.getDbPathOrUrl())
        sparql.setMethod(POST)
        sparql.setRequestMethod(URLENCODED)

        prop_id = "http://example.org/property/id"
        prop_citing = "http://example.org/property/citing"
        prop_cited = "http://example.org/property/cited"
        prop_creation = "http://example.org/property/creation"
        prop_timespan = "http://example.org/property/timespan"
        prop_author_sc = "http://example.org/property/authorSelfCitation"
        prop_journal_sc = "http://example.org/property/journalSelfCitation"
        citation_type = "http://example.org/type/Citation"

        triples = []

        with open(path, "r", encoding="utf-8") as file:
            reader = csv.DictReader(file)
            for row in reader:
                citation_id = row.get("oci", "")
                if citation_id is None or str(citation_id) == "":
                    continue

                citation_uri = "<" + self._citation_uri(citation_id) + ">"
                safe_id = self._escape_literal(citation_id)
                safe_citing = self._escape_literal(row.get("citing", ""))
                safe_cited = self._escape_literal(row.get("cited", ""))
                safe_creation = self._escape_literal(row.get("creation", ""))
                safe_timespan = self._escape_literal(row.get("timespan", ""))
                safe_author_sc = self._escape_literal(row.get("author_sc", ""))
                safe_journal_sc = self._escape_literal(row.get("journal_sc", ""))

                triples.append(f'{citation_uri} a <{citation_type}> .')
                triples.append(f'{citation_uri} <{prop_id}> "{safe_id}" .')
                triples.append(f'{citation_uri} <{prop_citing}> "{safe_citing}" .')
                triples.append(f'{citation_uri} <{prop_cited}> "{safe_cited}" .')
                triples.append(f'{citation_uri} <{prop_creation}> "{safe_creation}" .')
                triples.append(f'{citation_uri} <{prop_timespan}> "{safe_timespan}" .')
                triples.append(f'{citation_uri} <{prop_author_sc}> "{safe_author_sc}" .')
                triples.append(f'{citation_uri} <{prop_journal_sc}> "{safe_journal_sc}" .')

                if len(triples) >= 800:
                    query = "INSERT DATA { " + " ".join(triples) + " }"
                    sparql.setQuery(query)
                    sparql.query()
                    triples = []

        if len(triples) > 0:
            query = "INSERT DATA { " + " ".join(triples) + " }"
            sparql.setQuery(query)
            sparql.query()

        return True


class CitationQueryHandler(QueryHandler):
    def __init__(self):
        super().__init__()

    def _run_select_query(self, query):
        sparql = SPARQLWrapper(self.getDbPathOrUrl())
        sparql.setQuery(query)
        sparql.setReturnFormat(JSON)
        response = sparql.query().convert()

        rows = []
        variables = response.get("head", {}).get("vars", [])
        for item in response.get("results", {}).get("bindings", []):
            row = {}
            for variable in variables:
                if variable in item:
                    row[variable] = item[variable]["value"]
                else:
                    row[variable] = ""
            rows.append(row)

        return pd.DataFrame(rows)

    def getById(self, id):
        safe_id = str(id).replace("\\", "\\\\").replace('"', '\\"')
        query = f'''
        SELECT ?id ?citing ?cited ?creation ?timespan ?author_sc ?journal_sc
        WHERE {{
            ?citation <http://example.org/property/id> ?id .
            ?citation <http://example.org/property/citing> ?citing .
            ?citation <http://example.org/property/cited> ?cited .
            ?citation <http://example.org/property/creation> ?creation .
            ?citation <http://example.org/property/timespan> ?timespan .
            ?citation <http://example.org/property/authorSelfCitation> ?author_sc .
            ?citation <http://example.org/property/journalSelfCitation> ?journal_sc .
            FILTER(str(?id) = "{safe_id}")
        }}
        '''
        return self._run_select_query(query)

    def getAllCitations(self):
        query = '''
        SELECT ?id ?citing ?cited ?creation ?timespan ?author_sc ?journal_sc
        WHERE {
            ?citation <http://example.org/property/id> ?id .
            ?citation <http://example.org/property/citing> ?citing .
            ?citation <http://example.org/property/cited> ?cited .
            ?citation <http://example.org/property/creation> ?creation .
            ?citation <http://example.org/property/timespan> ?timespan .
            ?citation <http://example.org/property/authorSelfCitation> ?author_sc .
            ?citation <http://example.org/property/journalSelfCitation> ?journal_sc .
        }
        '''
        return self._run_select_query(query)

    def getAllAuthorSelfCitations(self):
        all_citations = self.getAllCitations()
        if all_citations.empty or "author_sc" not in all_citations.columns:
            return pd.DataFrame()
        return all_citations[all_citations["author_sc"].astype(str).str.lower() == "yes"]

    def getAllJournalSelfCitations(self):
        all_citations = self.getAllCitations()
        if all_citations.empty or "journal_sc" not in all_citations.columns:
            return pd.DataFrame()
        return all_citations[all_citations["journal_sc"].astype(str).str.lower() == "yes"]

    def _duration_to_years(self, value):
        if value is None:
            return None
        text = str(value)
        match = re.match(r"^P(\d+)Y$", text)
        if match:
            return int(match.group(1))
        return None

    def getCitationsWithinTimespan(self, min_timespan, max_timespan):
        all_citations = self.getAllCitations()
        if all_citations.empty:
            return all_citations

        min_years = self._duration_to_years(min_timespan)
        max_years = self._duration_to_years(max_timespan)
        rows = []

        for _, row in all_citations.iterrows():
            years = self._duration_to_years(row.get("timespan", ""))
            if years is None:
                continue
            if min_years is not None and years < min_years:
                continue
            if max_years is not None and years > max_years:
                continue
            rows.append(dict(row))

        return pd.DataFrame(rows)

    def getCitationsWithinDate(self, start_date, end_date):
        all_citations = self.getAllCitations()
        if all_citations.empty:
            return all_citations

        rows = []
        for _, row in all_citations.iterrows():
            creation = str(row.get("creation", ""))
            if start_date is not None and str(start_date) != "" and creation < str(start_date):
                continue
            if end_date is not None and str(end_date) != "" and creation > str(end_date):
                continue
            rows.append(dict(row))

        return pd.DataFrame(rows)


# QUERY ENGINES

class BasicQueryEngine:
    def __init__(self):
        self.citationQuery = []
        self.bibliographicEntityQuery = []

    def cleanCitationHandlers(self):
        self.citationQuery = []
        return True

    def cleanBibliographicEntityHandlers(self):
        self.bibliographicEntityQuery = []
        return True

    def addCitationHandler(self, handler):
        self.citationQuery.append(handler)
        return True

    def addBibliographicEntityHandler(self, handler):
        self.bibliographicEntityQuery.append(handler)
        return True

    def _get_value(self, row, key):
        if key not in row:
            return ""
        value = row.get(key)
        if pd.isna(value):
            return ""
        return str(value)

    def _build_bibliographic_entity_from_row(self, row):
        entity = BibliographicEntity()

        if "internal_id" in row and not pd.isna(row.get("internal_id")):
            entity.ids = [str(row.get("internal_id"))]
        elif "entity_id" in row and not pd.isna(row.get("entity_id")):
            entity.ids = [str(row.get("entity_id"))]
        else:
            entity.ids = []

        entity.title = self._get_value(row, "title")
        entity.publication_date = self._get_value(row, "publication_date")
        entity.venue = self._get_value(row, "venue")

        authors_value = row.get("authors", "[]")
        if pd.isna(authors_value):
            entity.authors = []
        else:
            try:
                entity.authors = json.loads(authors_value)
            except Exception:
                entity.authors = []

        return entity

    def _build_citation_from_row(self, row, citation_class=Citation):
        citation = citation_class()
        citation.ids = [self._get_value(row, "id")]
        citation.creation = self._get_value(row, "creation")
        citation.timespan = self._get_value(row, "timespan")

        citing = BibliographicEntity()
        citing.ids = [self._get_value(row, "citing")]

        cited = BibliographicEntity()
        cited.ids = [self._get_value(row, "cited")]

        citation.citing_entity = citing
        citation.cited_entity = cited
        return citation

    def getEntityById(self, id):
        for handler in self.bibliographicEntityQuery:
            data = handler.getById(id)
            if len(data.index) > 0:
                row = data.iloc[0]
                entity = self._build_bibliographic_entity_from_row(row)

                entity.ids = []
                if "entity_id" in data.columns:
                    for value in data["entity_id"].tolist():
                        if pd.notna(value):
                            entity.ids.append(str(value))

                if len(entity.ids) == 0 and "internal_id" in row and pd.notna(row.get("internal_id")):
                    entity.ids.append(str(row.get("internal_id")))

                return entity

        for handler in self.citationQuery:
            data = handler.getById(id)
            if len(data.index) > 0:
                row = data.iloc[0]
                if str(row.get("author_sc", "")).lower() == "yes":
                    return self._build_citation_from_row(row, AuthorSelfCitation)
                if str(row.get("journal_sc", "")).lower() == "yes":
                    return self._build_citation_from_row(row, JournalSelfCitation)
                return self._build_citation_from_row(row, Citation)

        return None

    def getAllCitations(self):
        result = []
        for handler in self.citationQuery:
            data = handler.getAllCitations()
            for _, row in data.iterrows():
                result.append(self._build_citation_from_row(row, Citation))
        return result

    def getAllAuthorSelfCitations(self):
        result = []
        for handler in self.citationQuery:
            data = handler.getAllAuthorSelfCitations()
            for _, row in data.iterrows():
                result.append(self._build_citation_from_row(row, AuthorSelfCitation))
        return result

    def getAllJournalSelfCitations(self):
        result = []
        for handler in self.citationQuery:
            data = handler.getAllJournalSelfCitations()
            for _, row in data.iterrows():
                result.append(self._build_citation_from_row(row, JournalSelfCitation))
        return result

    def getCitationsWithinTimespan(self, min_timespan, max_timespan):
        result = []
        for handler in self.citationQuery:
            data = handler.getCitationsWithinTimespan(min_timespan, max_timespan)
            for _, row in data.iterrows():
                result.append(self._build_citation_from_row(row, Citation))
        return result

    def getCitationsWithinDate(self, start_date, end_date):
        result = []
        for handler in self.citationQuery:
            data = handler.getCitationsWithinDate(start_date, end_date)
            for _, row in data.iterrows():
                result.append(self._build_citation_from_row(row, Citation))
        return result

    def getAllBibliographicEntities(self):
        result = []
        for handler in self.bibliographicEntityQuery:
            data = handler.getAllBibliographicEntities()
            for _, row in data.iterrows():
                result.append(self._build_bibliographic_entity_from_row(row))
        return result

    def getBibliographicEntitiesWithTitle(self, title):
        result = []
        for handler in self.bibliographicEntityQuery:
            data = handler.getBibliographicEntitiesWithTitle(title)
            for _, row in data.iterrows():
                result.append(self._build_bibliographic_entity_from_row(row))
        return result

    def getBibliographicEntitiesWithAuthor(self, author):
        result = []
        for handler in self.bibliographicEntityQuery:
            data = handler.getBibliographicEntitiesWithAuthor(author)
            for _, row in data.iterrows():
                result.append(self._build_bibliographic_entity_from_row(row))
        return result

    def getBibliographicEntitiesWithinPublicationDate(self, start_date, end_date):
        result = []
        for handler in self.bibliographicEntityQuery:
            data = handler.getBibliographicEntitiesWithinPublicationDate(start_date, end_date)
            for _, row in data.iterrows():
                result.append(self._build_bibliographic_entity_from_row(row))
        return result

    def getBibliographicEntitiesWithinDate(self, start_date, end_date):
        return self.getBibliographicEntitiesWithinPublicationDate(start_date, end_date)

    def getBibliographicEntitiesWithVenue(self, venue):
        result = []
        for handler in self.bibliographicEntityQuery:
            data = handler.getBibliographicEntitiesWithVenue(venue)
            for _, row in data.iterrows():
                result.append(self._build_bibliographic_entity_from_row(row))
        return result


class FullQueryEngine(BasicQueryEngine):
    def __init__(self):
        super().__init__()

    def getAuthorSelfCitationsByName(self, author_name):
        result = []
        citations = self.getAllAuthorSelfCitations()

        for citation in citations:
            citing_id = ""
            cited_id = ""

            if len(citation.getCitingEntity().getIds()) > 0:
                citing_id = citation.getCitingEntity().getIds()[0]
            if len(citation.getCitedEntity().getIds()) > 0:
                cited_id = citation.getCitedEntity().getIds()[0]

            citing_entity = self.getEntityById(citing_id)
            cited_entity = self.getEntityById(cited_id)

            if citing_entity is None or cited_entity is None:
                continue

            found = False
            for citing_author in citing_entity.getAuthors():
                if str(author_name).lower() in citing_author.lower():
                    for cited_author in cited_entity.getAuthors():
                        if str(author_name).lower() in cited_author.lower():
                            found = True

            if found:
                citation.citing_entity = citing_entity
                citation.cited_entity = cited_entity
                result.append(citation)

        return result

    def getJournalSelfCitationsByName(self, journal_name):
        result = []
        citations = self.getAllJournalSelfCitations()

        for citation in citations:
            citing_id = ""
            cited_id = ""

            if len(citation.getCitingEntity().getIds()) > 0:
                citing_id = citation.getCitingEntity().getIds()[0]
            if len(citation.getCitedEntity().getIds()) > 0:
                cited_id = citation.getCitedEntity().getIds()[0]

            citing_entity = self.getEntityById(citing_id)
            cited_entity = self.getEntityById(cited_id)

            if citing_entity is None or cited_entity is None:
                continue

            if str(journal_name).lower() in citing_entity.getVenue().lower() and str(journal_name).lower() in cited_entity.getVenue().lower():
                citation.citing_entity = citing_entity
                citation.cited_entity = cited_entity
                result.append(citation)

        return result

    def getCitationsOfBibEntityByTitleWithinDate(self, bib_entity_title, min_date, max_date):
        result = []
        citations = self.getCitationsWithinDate(min_date, max_date)

        for citation in citations:
            cited_id = ""
            citing_id = ""

            if len(citation.getCitedEntity().getIds()) > 0:
                cited_id = citation.getCitedEntity().getIds()[0]
            if len(citation.getCitingEntity().getIds()) > 0:
                citing_id = citation.getCitingEntity().getIds()[0]

            cited_entity = self.getEntityById(cited_id)
            citing_entity = self.getEntityById(citing_id)

            if cited_entity is None:
                continue

            if str(bib_entity_title).lower() in cited_entity.getTitle().lower():
                if citing_entity is not None:
                    citation.citing_entity = citing_entity
                citation.cited_entity = cited_entity
                result.append(citation)

        return result

    def getReferencesOfBibEntityByTitleWithinTimespan(self, bib_entity_title, min_timespan, max_timespan):
        result = []
        citations = self.getCitationsWithinTimespan(min_timespan, max_timespan)

        for citation in citations:
            citing_id = ""
            cited_id = ""

            if len(citation.getCitingEntity().getIds()) > 0:
                citing_id = citation.getCitingEntity().getIds()[0]
            if len(citation.getCitedEntity().getIds()) > 0:
                cited_id = citation.getCitedEntity().getIds()[0]

            citing_entity = self.getEntityById(citing_id)
            cited_entity = self.getEntityById(cited_id)

            if citing_entity is None:
                continue

            if str(bib_entity_title).lower() in citing_entity.getTitle().lower():
                citation.citing_entity = citing_entity
                if cited_entity is not None:
                    citation.cited_entity = cited_entity
                result.append(citation)

        return result
