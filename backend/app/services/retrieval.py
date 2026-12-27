"""Keyword and entity-backed evidence retrieval across ingested forensic files."""

from __future__ import annotations

from collections import defaultdict

from app.schemas.investigation import ExtractedOccurrence, RetrievalMatch, RetrievalResponse
from app.services.ingestion import IngestedFile


def search_evidence(
    case_id: str,
    ingested_files: list[IngestedFile],
    occurrences: list[ExtractedOccurrence],
    query: str,
    limit: int = 50,
) -> RetrievalResponse:
    """
    Search all ingested evidence lines for keyword or entity matches, returning
    exact 1-based file and line references ranked by match quality.
    """
    cleaned = query.strip()
    if not cleaned:
        return RetrievalResponse(case_id=case_id, query=query, total_matches=0, matches=[])

    query_lower = cleaned.lower()
    tokens = [tok for tok in query_lower.split() if tok]

    line_entities: dict[tuple[str, int], list[str]] = defaultdict(list)
    for occ in occurrences:
        key = (occ.source_ref.file_name, occ.source_ref.line_number)
        if occ.canonical_value not in line_entities[key]:
            line_entities[key].append(occ.canonical_value)

    matches: list[RetrievalMatch] = []
    for ingested in ingested_files:
        fname = ingested.info.file_name
        for ln, line in enumerate(ingested.raw_lines, start=1):
            if not line.strip():
                continue
            line_lower = line.lower()
            ents = line_entities.get((fname, ln), [])
            exact_phrase = query_lower in line_lower
            token_hits = sum(1 for tok in tokens if tok in line_lower)
            entity_exact = any(e.lower() == query_lower for e in ents)

            if not exact_phrase and token_hits == 0 and not entity_exact:
                continue

            score = 0.0
            if exact_phrase:
                score += 1.0
            if entity_exact:
                score += 0.5
            if tokens:
                score += 0.4 * (token_hits / len(tokens))

            matches.append(
                RetrievalMatch(
                    file_name=fname,
                    line_number=ln,
                    snippet=line.strip()[:240],
                    matched_entities=ents,
                    score=round(score, 3),
                )
            )

    matches.sort(key=lambda m: (-m.score, m.file_name, m.line_number))
    total = len(matches)
    return RetrievalResponse(
        case_id=case_id,
        query=query,
        total_matches=total,
        matches=matches[:limit],
    )
