"""Entity normalisation, deduplication, and confidence scoring."""

from __future__ import annotations

from collections import defaultdict

from app.schemas.investigation import ExtractedEntity, ExtractedOccurrence, SourceReference


def make_entity_id(entity_type: str, canonical_value: str) -> str:
    """Create a deterministic unique identifier for an entity node."""
    return f"{entity_type}:{canonical_value}"


def normalise_and_deduplicate(occurrences: list[ExtractedOccurrence]) -> list[ExtractedEntity]:
    """
    Group raw ExtractedOccurrence items by (entity_type, canonical_value),
    deduplicate source references, and compute deterministic confidence scores.
    """
    grouped: dict[tuple[str, str], list[ExtractedOccurrence]] = defaultdict(list)
    for occ in occurrences:
        grouped[(occ.entity_type, occ.canonical_value)].append(occ)

    entities: list[ExtractedEntity] = []
    for (entity_type, canonical_value), items in sorted(
        grouped.items(), key=lambda kv: (-len({i.source_ref.file_name for i in kv[1]}), kv[0][0], kv[0][1])
    ):
        raw_values = sorted({item.raw_value for item in items})
        seen_refs: set[tuple[str, int]] = set()
        source_refs: list[SourceReference] = []
        source_files: set[str] = set()

        for item in items:
            ref_key = (item.source_ref.file_name, item.source_ref.line_number)
            source_files.add(item.source_ref.file_name)
            if ref_key not in seen_refs:
                seen_refs.add(ref_key)
                source_refs.append(item.source_ref)

        source_refs.sort(key=lambda r: (r.file_name, r.line_number))

        # Deterministic confidence: base 0.75 + multi-source bonus + repeated occurrence bonus (capped at 0.99)
        file_bonus = min(0.18, 0.06 * max(0, len(source_files) - 1))
        occ_bonus = min(0.06, 0.02 * max(0, len(source_refs) - 1))
        confidence = round(min(0.99, 0.75 + file_bonus + occ_bonus), 2)

        entities.append(
            ExtractedEntity(
                entity_id=make_entity_id(entity_type, canonical_value),
                entity_type=entity_type,
                raw_values=raw_values,
                canonical_value=canonical_value,
                display_label=canonical_value,
                occurrences=len(source_refs),
                confidence=confidence,
                source_files=sorted(source_files),
                source_refs=source_refs,
            )
        )

    return entities
