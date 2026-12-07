from impl1 import *

sqlite_path = "relational.db"
blazegraph_url = "http://192.168.78.189:9999/blazegraph/sparql"
metadata_path = "dh_metadata.json"
citations_path = "dh_citations.csv"


print("1. Uploading bibliographic metadata to SQLite...")
bib_upload = BibliographicEntityUploadHandler()
bib_upload.setDbPathOrUrl(sqlite_path)
print(bib_upload.pushDataToDb(metadata_path))


print("2. Uploading citation data to Blazegraph...")
cit_upload = CitationUploadHandler()
cit_upload.setDbPathOrUrl(blazegraph_url)
print(cit_upload.pushDataToDb(citations_path))


print("3. Creating query handlers...")
bib_query = BibliographicEntityQueryHandler()
bib_query.setDbPathOrUrl(sqlite_path)

cit_query = CitationQueryHandler()
cit_query.setDbPathOrUrl(blazegraph_url)


print("4. Creating full query engine...")
engine = FullQueryEngine()
engine.addBibliographicEntityHandler(bib_query)
engine.addCitationHandler(cit_query)


print("5. Testing bibliographic entities...")
entities = engine.getAllBibliographicEntities()
print("Number of entities:", len(entities))

if len(entities) > 0:
    print("First entity title:", entities[0].getTitle())
    print("First entity IDs:", entities[0].getIds())
    print("First entity authors:", entities[0].getAuthors())


print("6. Testing citations...")
citations = engine.getAllCitations()
print("Number of citations:", len(citations))

if len(citations) > 0:
    print("First citation ID:", citations[0].getIds())
    print("Citing entity ID:", citations[0].getCitingEntity().getIds())
    print("Cited entity ID:", citations[0].getCitedEntity().getIds())


print("7. Testing author self-citations...")
author_self_citations = engine.getAllAuthorSelfCitations()
print("Number of author self-citations:", len(author_self_citations))


print("8. Testing journal self-citations...")
journal_self_citations = engine.getAllJournalSelfCitations()
print("Number of journal self-citations:", len(journal_self_citations))


print("9. Testing date filtering...")
date_results = engine.getCitationsWithinDate("2020-01-01", "2024-12-31")
print("Citations within date range:", len(date_results))


print("10. Testing timespan filtering...")
timespan_results = engine.getCitationsWithinTimespan(1, 10)
print("Citations within timespan:", len(timespan_results))


print("11. Testing title search...")
title_results = engine.getBibliographicEntitiesWithTitle("data")
print("Entities with title containing 'data':", len(title_results))


print("12. Testing author search...")
author_results = engine.getBibliographicEntitiesWithAuthor("smith")
print("Entities with author containing 'smith':", len(author_results))


print("13. Testing venue search...")
venue_results = engine.getBibliographicEntitiesWithVenue("journal")
print("Entities with venue containing 'journal':", len(venue_results))


print("14. Testing full query: author self-citations by name...")
full_author_results = engine.getAuthorSelfCitationsByName("smith")
print("Author self-citations by name:", len(full_author_results))


print("15. Testing full query: journal self-citations by name...")
full_journal_results = engine.getJournalSelfCitationsByName("journal")
print("Journal self-citations by name:", len(full_journal_results))


print("Testing completed.")