"""Literal matching for compact text expense reports."""

import re
from decimal import Decimal


def extract_labels(value: str | None) -> list[str]:
    """Return distinct nonempty parenthesized labels in their original order."""
    labels = []
    seen = set()
    for item in re.findall(r"\(([^()]*)\)", value or ""):
        label = " ".join(item.split())
        if label and label.casefold() not in seen:
            labels.append(label)
            seen.add(label.casefold())
    return labels


def project_name_without_labels(value: str) -> str:
    return " ".join(re.sub(r"\([^()]*\)", " ", value).strip(" )").split())


def match_amount_first_project(source: str, amount: Decimal, projects) -> tuple[str, str, str] | None:
    """Match a complete existing project name after a leading amount, without guessing aliases."""
    match = re.fullmatch(r"\s*(\d+(?:[.,]\d{1,4})?)\s+(.+?)\s*", source, re.DOTALL)
    if not match or Decimal(match.group(1).replace(",", ".")) != amount:
        return None
    remainder = match.group(2)
    matches = []
    for project in projects:
        name = project["name"].strip()
        if not name:
            continue
        pattern = r"\s+".join(re.escape(word) for word in name.split())
        found = re.fullmatch(rf"({pattern})\s*\)?\s*(?:\([^()]*\)\s*)*", remainder, re.IGNORECASE)
        if found:
            matches.append((project, found.group(1)))
    if len(matches) != 1 or matches[0][0]["is_archived"]:
        return None
    evidence = matches[0][1]
    return evidence, evidence, match.group(1)

