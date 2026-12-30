"""Validate one feature's clarify or analyze records, from JSON stdin to JSON stdout.

The caller supplies the original scan independently of the grouped choices.
Structural validity neither authenticates a source nor passes a gate.
"""

import json
import re
import sys
from collections import Counter, defaultdict
from copy import deepcopy
from graphlib import CycleError, TopologicalSorter
from urllib.parse import urlsplit


SIZE_DECISION = "size-delivery"
SIZE_OPTIONS = {"A": "Split", "B": "Keep one PR with #176 checkpoints", "C": "Trim scope"}


def _record(value, name, required, optional=()):
    if not isinstance(value, dict):
        raise ValueError(f"{name} must be an object")
    missing = set(required) - value.keys()
    if missing:
        raise ValueError(f"{name} missing {', '.join(sorted(missing))}")
    if value.keys() - set(required) - set(optional):
        raise ValueError(f"unexpected field in {name}")


def _text(value, name):
    if not isinstance(value, str) or not value.strip() or not value.isprintable():
        raise ValueError(f"invalid {name}")


def _link(value, *, document=False):
    _text(value, "link")
    url = urlsplit(value)
    if re.search(r"[\s\\]", value) or value.startswith("/"):
        raise ValueError("invalid link")
    if url.scheme:
        if url.scheme != "https" or not url.hostname or url.username is not None or url.port == 0:
            raise ValueError("invalid HTTPS link")
    elif document and url.path and url.fragment and ".." not in url.path.split("/"):
        return
    elif not url.path.endswith(".md") and not (value.startswith("#") and url.fragment):
        raise ValueError("expected an HTTPS or document link")


def _array(value, name):
    if not isinstance(value, list):
        raise ValueError(f"{name} must be an array")
    return value


def _identifier(value, pattern, name):
    if not isinstance(value, str) or not re.fullmatch(pattern, value):
        raise ValueError(f"invalid {name}")


def _qid(value):
    _identifier(value, r"Q[1-9][0-9]*", "question ID")


def _finding_id(value):
    _identifier(value, r"[A-Za-z][A-Za-z0-9_-]*", "finding ID")


def _presentation_id(value):
    _identifier(value, r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}", "presentation ID")


def _pass(value):
    if type(value) is not int or value < 1:
        raise ValueError("invalid analysis pass")


def _stage(record):
    if record["gate"] not in ("clarify", "analyze"):
        raise ValueError("expected clarify or analyze")
    _text(record["revision"], "revision")


def _scope(record, feature):
    if record["feature"] != feature:
        raise ValueError("record belongs to another feature")
    for key in ("scope", "rationale"):
        _text(record[key], key)
    for premise in _array(record["premises"], "premises"):
        _text(premise, "premise")


def _evidence(record, feature):
    _record(record, "evidence", ("feature", "authority", "author", "answer", "source",
                                 "revision", "scope", "premises", "rationale"),
            ("supersedes", "rule", "approval", "verification"))
    _scope(record, feature)
    if record["authority"] not in ("human", "rule"):
        raise ValueError("invalid evidence authority")
    for key in ("author", "answer", "revision"):
        _text(record[key], key)
    _link(record["source"], document=record["authority"] == "rule")
    if "supersedes" in record:
        _link(record["supersedes"])
    if "rule" in record:
        _text(record["rule"], "rule")
    if "approval" in record:
        _link(record["approval"])
    if "verification" in record:
        check = record["verification"]
        _record(check, "verification", (), ("at", "kind", "revision", "constitution", "rule", "answer",
                                             "source", "author", "approval", "scope", "premises", "supersedes"))
        for key, value in check.items():
            if key == "premises":
                for premise in _array(value, key):
                    _text(premise, "premise")
            else:
                _text(value, key)


def _reply(record, feature):
    _record(record, "reply", ("feature", "gate", "revision", "author", "source", "answers"),
            ("presentation_id",))
    if record["feature"] != feature:
        raise ValueError("reply belongs to another feature")
    _stage(record)
    _text(record["author"], "author")
    _link(record["source"])
    if "presentation_id" in record:
        _presentation_id(record["presentation_id"])
    if not isinstance(record["answers"], dict) or not record["answers"]:
        raise ValueError("expected named answers")
    for qid, answer in record["answers"].items():
        _qid(qid)
        _text(answer, "answer")


def _finding(record):
    _record(record, "finding", ("revision", "pass", "id", "severity", "location", "summary", "source"))
    _finding_id(record["id"])
    _pass(record["pass"])
    if record["severity"] not in ("LOW", "MEDIUM", "HIGH", "CRITICAL"):
        raise ValueError("invalid finding severity")
    for key in ("revision", "location", "summary"):
        _text(record[key], key)
    _link(record["source"])


def _choice(record, feature):
    _record(record, "choice", ("feature", "id", "question", "scope", "premises", "consequences",
                               "prerequisites", "options", "recommendation", "rationale",
                               "requirements", "findings", "evidence"), ("decision", "presented", "escalation"))
    _qid(record["id"])
    if "decision" in record:
        _text(record["decision"], "decision")
    if "escalation" in record:
        _text(record["escalation"], "escalation")
    if "presented" in record:
        shown = record["presented"]
        _record(shown, "presentation", ("gate", "revision", "status"), ("presentation_id",))
        _stage(shown)
        if "presentation_id" in shown:
            _presentation_id(shown["presentation_id"])
        if shown["status"] not in ("ready", "blocked", "settled", "superseded"):
            raise ValueError("invalid presentation status")
    _scope(record, feature)
    for key in ("question", "consequences", "recommendation"):
        _text(record[key], key)
    for qid in _array(record["prerequisites"], "prerequisites"):
        _qid(qid)
    options = record["options"]
    if not isinstance(options, dict) or record["recommendation"] not in options:
        raise ValueError("recommendation must name a current option")
    for name, description in options.items():
        _text(name, "option")
        _text(description, "option description")
    if not _array(record["requirements"], "requirements"):
        raise ValueError("missing requirement links")
    for link in record["requirements"]:
        _link(link)
    for finding in _array(record["findings"], "findings"):
        _finding(finding)
    for evidence in _array(record["evidence"], "evidence"):
        _evidence(evidence, feature)


def _inventory(scan, revision):
    _record(scan, "scan", ("revision", "pass", "finding_ids"))
    if scan["revision"] != revision:
        raise ValueError("stale scan revision")
    _pass(scan["pass"])
    expected = set()
    for fid in _array(scan["finding_ids"], "finding_ids"):
        _finding_id(fid)
        if fid in expected:
            raise ValueError(f"duplicate scan ID: {fid}")
        expected.add(fid)
    return expected


def _dispositions(view, scan, expected):
    """Count only current output, never historical or superseded coverage."""
    dispositions = {}
    for status in ("ready", "blocked", "settled"):
        for choice in view[status]:
            for finding in choice["findings"]:
                fid = finding["id"]
                if not scan or finding["revision"] != scan["revision"] or finding["pass"] != scan["pass"]:
                    raise ValueError(f"finding {fid} does not belong to this scan")
                if fid in dispositions:
                    raise ValueError(f"multiple dispositions for {fid}")
                dispositions[fid] = {
                    "choice": choice["id"], "status": status, "source": finding["source"],
                    "revision": finding["revision"], "pass": finding["pass"],
                }
    missing = expected - dispositions.keys()
    unknown = dispositions.keys() - expected
    if missing or unknown:
        raise ValueError(f"finding coverage mismatch: missing {sorted(missing)}, unknown {sorted(unknown)}")
    return dispositions


def _identity(item):
    # The caller supplies the same decision label only after checking equivalence.
    return item.get("decision", item["question"]), item["scope"], item["consequences"]


def _terms(item):
    # The agent's recommendation is presentation, not part of the decision a human answered.
    return (_identity(item), tuple(sorted(item["premises"])), tuple(sorted(item["options"].items())),
            tuple(sorted(item["prerequisites"])))


def _coverage_key(item):
    return _identity(item), frozenset(item["requirements"])


def _add_evidence(item, evidence):
    normalized = dict(evidence, premises=sorted(evidence["premises"]))
    if not any(dict(old, premises=sorted(old["premises"])) == normalized for old in item["evidence"]):
        item["evidence"].append(evidence)


def _coalesce(candidates, previous):
    items = deepcopy(candidates)
    published = defaultdict(set)
    for old in previous:
        published[_terms(old)].add(old["question"])
    ids = set()
    for item in items:
        if item["id"] in ids:
            raise ValueError(f"duplicate current choice: {item['id']}")
        ids.add(item["id"])
        item.pop("presented", None)

    # Each merge can make dependents equivalent, even when listed before their prerequisites.
    while True:
        groups = {}
        findings = defaultdict(dict)
        aliases = {}
        for item in items:
            terms = _terms(item)
            group = groups.setdefault(terms, item)
            # Only identical references from different phrasings may overlap.
            seen = set()
            for finding in item["findings"]:
                fid = finding["id"]
                if fid in seen or findings[terms].setdefault(fid, finding) != finding:
                    raise ValueError(f"multiple dispositions for {fid}")
                seen.add(fid)
            if group is item:
                continue
            if item["question"] in published[terms] and group["question"] not in published[terms]:
                group["question"] = item["question"]
            aliases[item["id"]] = group["id"]
            if "escalation" in item:
                group["escalation"] = item["escalation"]
            group["requirements"] = list(dict.fromkeys(group["requirements"] + item["requirements"]))
            for evidence in item["evidence"]:
                _add_evidence(group, evidence)
        if not aliases:
            return items
        for terms, item in groups.items():
            item["findings"] = list(findings[terms].values())
            item["prerequisites"] = list(dict.fromkeys(aliases.get(q, q) for q in item["prerequisites"]))
        items = list(groups.values())


def _dependency_order(choices):
    graph = TopologicalSorter({item["id"]: item["prerequisites"] for item in choices})
    try:
        return list(graph.static_order())
    except CycleError as exc:
        raise ValueError(f"dependency cycle: {exc.args[1]}") from exc


def _group(previous, candidates):
    """Map scan-local numbers to stable IDs without assigning a legacy collision."""
    owners = defaultdict(set)
    for item in previous:
        owners[item["id"]].add(_identity(item))
    # Superseded aliases stay reserved, but a currently published ID wins over them.
    indexes = {}
    for retired in (True, False):
        found = (defaultdict(set), defaultdict(set), defaultdict(set))
        for item in previous:
            if len(owners[item["id"]]) == 1 and (item.get("presented", {}).get("status") == "superseded") == retired:
                for index, key in zip(found, (_identity(item), _terms(item), _coverage_key(item))):
                    index[key].add(item["id"])
        indexes[retired] = found
    historical, exact, covered = (defaultdict(set, {**old, **new})
                                  for old, new in zip(indexes[True], indexes[False]))
    highest = max((int(qid[1:]) for qid in owners), default=0)
    groups = _coalesce(candidates, previous)
    aliases = {item["id"]: item for item in groups}
    for item in groups:
        missing = set(item["prerequisites"]) - aliases.keys()
        if missing:
            raise ValueError(f"{item['id']} missing prerequisites: {sorted(missing)}")
    variants = Counter(_identity(item) for item in groups)
    ordered = [aliases[local] for local in _dependency_order(groups)]

    def match(recovered):
        # Compare prerequisites by their historical IDs, not by scan-local numbers.
        matches = {}
        for item in ordered:
            parents = [matches[p] or ({recovered[p]} if p in recovered else set()) for p in item["prerequisites"]]
            ids = set()
            if all(len(parent) == 1 for parent in parents):
                stable = [next(iter(parent)) for parent in parents]
                ids = exact[_terms(dict(item, prerequisites=stable))]
            identity = _identity(item)
            if not ids and variants[identity] == 1 and len(historical[identity]) == 1:
                ids = historical[identity]
            matches[item["id"]] = ids
        reserved = {qid for ids in matches.values() for qid in ids}
        claims = Counter(qid for item in groups for qid in covered[_coverage_key(item)])
        found = {}
        for item in groups:
            # Only a one-to-one link match can recover a reopened variant.
            linked = covered[_coverage_key(item)]
            if not matches[item["id"]] and len(linked) == 1:
                qid, = linked
                if qid not in reserved and claims[qid] == 1:
                    found[item["id"]] = qid
        return matches, found

    # Recovered prerequisites can enable exact matches for their dependents; never guess if this does not settle.
    recovered = {}
    for _ in range(len(groups) + 1):
        matches, found = match(recovered)
        if found == recovered:
            break
        recovered = found
    else:
        recovered = {}
        matches, _ = match(recovered)
    used = set()
    next_number = highest + 1
    for item in groups:
        ids = matches[item["id"]] or ({recovered[item["id"]]} if item["id"] in recovered else set())
        qid = next(iter(ids)) if len(ids) == 1 else None
        if not qid or qid in used:
            qid = item["id"]
            if int(qid[1:]) <= highest:
                while f"Q{next_number}" in aliases or f"Q{next_number}" in used:
                    next_number += 1
                qid = f"Q{next_number}"
        item["id"] = qid
        used.add(qid)
    for item in groups:
        item["prerequisites"] = list(dict.fromkeys(
            aliases[qid]["id"] if qid in aliases else qid for qid in item["prerequisites"]))
    return groups, ordered


def _answer(item, raw, gate):
    text = raw.strip()
    options = item["options"]
    if re.match(r'''[>@`"']|(?:approve|accept|defer|stop|done|proceed|all|skip|not sure|either)\b''', text, re.I):
        return None
    if text.casefold() in ("yes", "recommended", "suggested"):
        text = item["recommendation"]
    matches = [name for name in options if name.casefold() == text.casefold()]
    if len(matches) == 1 and matches[0].casefold() != "short":
        answer = options[matches[0]]
    elif not matches and "Short" in options and len(text.split()) <= (5 if gate == "clarify" else 10):
        if text.endswith("?") or re.fullmatch(r"[A-Za-z](?:\s*(?:or|and|[/,])\s*[A-Za-z])?", text, re.I):
            return None
        answer = text
    else:
        return None
    if re.match(r"approve\b|accept\b.*\brisk\b", answer.strip(), re.I):
        return None
    return answer


def _unchanged(old, item):
    # A stale "yes" or "recommended" must not select a changed recommendation.
    return (_terms(old) == _terms(item) and old["question"] == item["question"]
            and old["recommendation"] == item["recommendation"]
            and old.get("escalation") == item.get("escalation")
            and set(old["requirements"]) == set(item["requirements"])
            and {f["id"]: {k: v for k, v in f.items() if k not in ("revision", "pass")}
                 for f in old["findings"]}
            == {f["id"]: {k: v for k, v in f.items() if k not in ("revision", "pass")}
                for f in item["findings"]})


def _attributed(author, link):
    """Reject obvious non-human or unanchored issue/PR sources, not authenticate identities."""
    login = author.strip().lstrip("@").casefold()
    if not login or login.endswith("[bot]") or login in ("copilot", "github-actions"):
        return False
    url = urlsplit(link)
    if re.search(r"/(?:issues|pull)/[0-9]+(?:/|$)", url.path):
        return bool(re.fullmatch(r"(?:issuecomment-|discussion_r|pullrequestreview-)[0-9]+", url.fragment))
    return bool(url.path and url.fragment)


def _applicable(item, evidence):
    return (evidence["scope"] == item["scope"]
            and sorted(evidence["premises"]) == sorted(item["premises"]))


def _document(link, revision):
    source = urlsplit(link)
    if not source.path or not source.fragment or ".." in source.path.split("/"):
        return False
    if not source.scheme:
        return True
    # A repository document URL must name the approved version, not a branch or PR body.
    blob = re.fullmatch(r"/[^/]+/[^/]+/blob/([0-9a-fA-F]{7,64})/.+", source.path)
    if re.fullmatch(r"commit:[0-9a-f]{40}", revision):
        revision = revision.removeprefix("commit:")
    return bool(blob and blob[1] == revision)


def _verified(item, evidence, check, history, data):
    """Check the caller's fresh comparison to the original, never a stored approval flag."""
    if (check.get("at") != data["revision"] or check.get("revision") != evidence["revision"]
            or check.get("answer") != evidence["answer"] or check.get("constitution") != "compatible"
            or not _applicable(item, evidence)):
        return False
    for key in ("source", "author", "approval", "rule", "scope", "supersedes"):
        if key in check and check[key] != evidence.get(key):
            return False
    if "premises" in check and sorted(check["premises"]) != sorted(evidence["premises"]):
        return False
    answer = evidence["answer"]
    if re.match(r'''[>@`"']|approve\b|accept\b.*\brisk\b|(?:recommended|suggested)$''', answer.strip(), re.I):
        return False
    if answer not in item["options"].values() and _answer(item, answer, data["gate"]) != answer:
        return False
    if evidence["authority"] == "rule":
        return (check.get("kind") == "binding-technical-rule"
                and {"source", "author", "approval", "rule", "scope", "premises"} <= check.keys()
                and evidence["approval"] != evidence["source"]
                and _attributed(evidence["author"], evidence["approval"])
                and _document(evidence["source"], evidence["revision"]))
    if (check.get("kind") != "feature-answer" or not {"source", "author", "scope", "premises"} <= check.keys()
            or not _attributed(evidence["author"], evidence["source"])):
        return False
    if "supersedes" in evidence:
        if not {"author", "source", "supersedes"} <= check.keys():
            return False
        # Only the one human source named as superseded is retired; other sources remain in conflict checks.
        targets = [old for old in history if old["source"] == evidence["supersedes"]]
        if (len(targets) == 1 and targets[0]["authority"] == "human"
                and evidence["source"] != evidence["supersedes"]):
            return True
    return any(_applicable(item, old)
               and all(old.get(k) == evidence.get(k)
                       for k in ("authority", "author", "answer", "source", "revision", "supersedes"))
               for old in history)


def _source_key(source):
    # Applying the same source again can change its rationale, not its identity.
    return tuple(source.get(k) for k in
                 ("authority", "author", "revision", "source", "answer", "rule", "approval", "supersedes"))


def _keeps_one_pr(choice):
    """Only the dedicated single MEDIUM SIZE decision answered Keep by humans."""
    if (choice.get("decision") != SIZE_DECISION or choice["options"] != SIZE_OPTIONS
            or len(choice["findings"]) != 1 or not choice["evidence"]):
        return False
    finding, = choice["findings"]
    return (finding["id"] == "SIZE" and finding["severity"] == "MEDIUM"
            and all(e["authority"] == "human" and e["answer"] == SIZE_OPTIONS["B"] for e in choice["evidence"]))


def _continuing_checkpoint(old, item):
    """Keeping one PR doesn't promise to reduce size, so the finding's recurrence isn't a failed fix.

    The human's Keep answer resolved any escalation on the old record. Changed terms, missing
    verification, conflicts and a current escalation still prevent reuse in _transitions.
    """
    if "escalation" in item or old["presented"]["gate"] != "analyze" or not _keeps_one_pr(old):
        return False
    return (item.get("decision") == SIZE_DECISION and item["options"] == SIZE_OPTIONS
            and len(item["findings"]) == 1 and item["findings"][0]["id"] == "SIZE"
            and item["findings"][0]["severity"] == "MEDIUM")


def _history(data, view):
    active = defaultdict(list)
    history = defaultdict(list)
    remediated = defaultdict(list)
    for old in data["previous"]:
        status = old.get("presented", {}).get("status")
        if status == "superseded":
            view["superseded"].append(old)
            continue
        active[old["id"]].append(old)
        prior = history[_terms(old)]
        for source in old["evidence"]:
            if not any(_source_key(entry) == _source_key(source) for entry in prior):
                prior.append(source)
        if status == "settled" and data["gate"] == "analyze":
            for finding in old["findings"]:
                if finding["pass"] < data["scan"]["pass"]:
                    remediated[finding["location"], finding["summary"]].append(old)

    return active, history, remediated


def _retire(data, previous, view):
    for old in previous:
        retired = deepcopy(old)
        retired["presented"] = dict(old.get("presented", {}),
                                    gate=old.get("presented", {}).get("gate", data["gate"]),
                                    revision=old.get("presented", {}).get("revision", data["revision"]),
                                    status="superseded")
        for source in retired["evidence"]:
            source.pop("verification", None)
        view["superseded"].append(retired)


def _transitions(data, choices, ordered, view):
    """Visit prerequisites first. Only fresh verification, not this reply, can release a dependent."""
    active, history, remediated = _history(data, view)
    failed = defaultdict(set)
    for item in choices:
        for finding in item["findings"]:
            key = finding["location"], finding["summary"]
            for old in remediated.get(key, ()):
                if not _continuing_checkpoint(old, item):
                    failed[item["id"]].update(e["answer"] for e in old["evidence"])
        if item["id"] in failed:
            item.setdefault("escalation", "reappeared after remediation")
    replies = _named_replies(data, choices, view)
    invalidated = set()
    verified = set()
    status = {}
    for item in ordered:
        qid = item["id"]
        ready = verified.issuperset(item["prerequisites"])
        status[qid] = "ready" if ready else "blocked"
        previous = active[qid]
        changed = previous and not any(_terms(old) == _terms(item) for old in previous)
        inherited = not invalidated.isdisjoint(item["prerequisites"])
        prior = history[_terms(item)]
        evidence = item["evidence"]
        item["evidence"] = []
        eligible = bool(evidence) and ready
        conflict = False
        for source in evidence:
            # Verification is input for this scan only. Replaying the view must not carry it forward.
            check = source.pop("verification", {})
            if not _verified(item, source, check, prior, data):
                eligible = False
            if check and check.get("constitution") != "compatible":
                conflict = True
            _add_evidence(item, source)
        replacing = [e for e in evidence if e["authority"] == "human" and "supersedes" in e]
        retired = {e["supersedes"] for e in replacing}
        remaining = [old for old in prior if old["source"] not in retired]
        replacement = (eligible and len(replacing) == 1 and len(prior) - len(remaining) == 1
                       and all(e["source"] not in retired for e in item["evidence"])
                       and replacing[0]["answer"] not in failed[qid])
        if "escalation" in item and not replacement:
            eligible = False
        if changed or inherited or replacement:
            invalidated.add(qid)
            _retire(data, previous, view)
            if not replacement or inherited:
                for answer, presentation_id in replies[qid]:
                    _reply_issue(view, qid, answer["source"], presentation_id, "choice or prerequisite changed")
                item["evidence"] = []
                continue
            # Keep the sources the correction did not supersede, so their conflicts still count.
            prior = remaining
            for old in remaining:
                if not any(_source_key(e) == _source_key(old) for e in item["evidence"]):
                    _add_evidence(item, {k: v for k, v in old.items() if k != "verification"})
        if ready:
            for answer, _ in replies[qid]:
                if replacement and (answer["source"] == replacing[0]["supersedes"] or
                                    all(answer[k] == replacing[0][k] for k in ("author", "source", "answer"))):
                    continue
                _add_evidence(item, answer)
        else:
            for answer, presentation_id in replies[qid]:
                _reply_issue(view, qid, answer["source"], presentation_id, "prerequisite is unresolved")
        if any(source["answer"] in failed[qid] for source in item["evidence"]):
            conflict = True
        if len({e["answer"] for e in prior + item["evidence"]}) > 1:
            for old in prior:
                _add_evidence(item, {k: v for k, v in old.items() if k != "verification"})
            conflict = True
        if ready and not conflict and (eligible or replies[qid]):
            status[qid] = "settled"
            if eligible:
                verified.add(qid)
            if _keeps_one_pr(item):
                # The human's Keep answered the escalation; a later failed fix escalates afresh.
                item.pop("escalation", None)
        elif prior:
            invalidated.add(qid)
    for item in choices:
        view[status[item["id"]]].append(item)
    current_ids = {item["id"] for item in choices}
    for qid, previous in active.items():
        if qid not in current_ids:
            _retire(data, previous, view)


def _reply_issue(view, qid, source, presentation_id, reason):
    entry = {"id": qid, "source": source, "presentation_id": presentation_id, "reason": reason}
    if entry not in view["reply_issues"]:
        view["reply_issues"].append(entry)


def _frozen_ready(data):
    """Check the original list before filtering individual replies against current choices."""
    if "presentation" not in data:
        return {}
    frozen = data["presentation"]
    _record(frozen, "presentation", ("gate", "revision", "presentation_id", "ready_ids", "prior_ids"))
    _stage(frozen)
    pid = frozen["presentation_id"]
    _presentation_id(pid)
    for prior in _array(frozen["prior_ids"], "prior presentation IDs"):
        _presentation_id(prior)
    for qid in _array(frozen["ready_ids"], "ready IDs"):
        _qid(qid)
    prior_ids = set(frozen["prior_ids"])
    expected = set(frozen["ready_ids"])
    if (frozen["gate"] != data["gate"] or pid in prior_ids
            or len(expected) != len(frozen["ready_ids"])):
        return {}

    shown = defaultdict(list)
    ambiguous = set()
    for old in data["previous"]:
        snapshot = old.get("presented")
        if not snapshot:
            continue
        other = snapshot.get("presentation_id")
        if other != pid:
            if other and snapshot["status"] in ("superseded", "settled") and other not in prior_ids:
                return {}
            if snapshot["gate"] == data["gate"] and snapshot["status"] in ("ready", "blocked"):
                ambiguous.add(old["id"])
            continue
        if (snapshot["gate"] != frozen["gate"] or snapshot["revision"] != frozen["revision"]
                or snapshot["status"] == "superseded"):
            return {}
        if snapshot["status"] == "ready":
            shown[old["id"]].append(old)
        else:
            ambiguous.add(old["id"])
    if shown.keys() != expected:
        return {}
    return {qid: records for qid, records in shown.items() if qid not in ambiguous}


def _named_replies(data, choices, view):
    """Resolve against the frozen presentation, never a newly allocated or unblocked ID. A reply without an ID can only
    mean the first list. After an earlier one, also a replaced or settled one, it has to name the ID."""
    shown = _frozen_ready(data)
    frozen = data.get("presentation", {})
    pid = frozen.get("presentation_id")
    first = not frozen.get("prior_ids") and all(
        old.get("presented", {}).get("presentation_id") == pid for old in data["previous"])
    available = {item["id"]: item for item in choices}
    answers = defaultdict(list)

    for reply in data["replies"]:
        matches = (reply["gate"] == data["gate"] and _attributed(reply["author"], reply["source"])
                   and reply.get("presentation_id", pid) == pid
                   and reply["revision"] == frozen.get("revision"))
        usable = {}
        for qid, raw in reply["answers"].items():
            records = shown.get(qid)
            item = available.get(qid)
            valid = matches and item and records and all(_unchanged(old, item) for old in records)
            if not valid:
                _reply_issue(view, qid, reply["source"], reply.get("presentation_id"),
                             "stale or ambiguous presentation")
                continue
            answer = _answer(item, raw, data["gate"])
            if not answer:
                _reply_issue(view, qid, reply["source"], reply.get("presentation_id"),
                             "ambiguous or invalid answer")
                continue
            usable[qid] = answer
        if "presentation_id" not in reply and not first:
            named = ", ".join(f"{qid}: {reply['answers'][qid].strip()}" for qid in usable)
            for qid in usable:
                _reply_issue(view, qid, reply["source"], None,
                             f"no presentation ID after an earlier list; answer again with: @copilot {pid} {named}")
            continue
        for qid, answer in usable.items():
            item = available[qid]
            evidence = {
                "feature": data["feature"], "authority": "human", "author": reply["author"],
                "answer": answer, "source": reply["source"], "revision": reply["revision"],
                "scope": item["scope"], "premises": item["premises"],
                "rationale": f"Explicit reply to {qid} in {data['gate']}",
            }
            answers[qid].append((evidence, pid))
    return answers


def reconcile(data):
    """Return a read-only decision view, not a gate result."""
    _record(data, "input", ("feature", "gate", "revision", "previous", "candidates", "replies"),
            ("scan", "presentation"))
    feature = data["feature"]
    _identifier(feature, r"[0-9]{3,}-[a-z0-9]+(?:-[a-z0-9]+)*", "feature")
    _stage(data)
    if data["gate"] == "clarify" and "scan" in data:
        raise ValueError("analysis scan supplied for clarification")
    scan = data.get("scan")
    expected = _inventory(scan, data["revision"]) if data["gate"] == "analyze" else set()
    for previous in _array(data["previous"], "previous"):
        _choice(previous, feature)
    for reply in _array(data["replies"], "replies"):
        _reply(reply, feature)

    view = {"ready": [], "blocked": [], "settled": [], "superseded": [], "reply_issues": []}
    for choice in _array(data["candidates"], "candidates"):
        _choice(choice, feature)
    choices, ordered = _group(data["previous"], data["candidates"])
    _transitions(data, choices, ordered, view)
    view["dispositions"] = _dispositions(view, scan, expected)
    return view


def _unique_object(pairs):
    # A normal JSON decoder silently keeps the last of two conflicting answers.
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON field")
        result[key] = value
    return result


def main():
    try:
        data = json.load(sys.stdin.buffer, object_pairs_hook=_unique_object)
        view = reconcile(data)
    except (ValueError, RecursionError) as exc:
        print(f"Invalid decision records: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(view))
    return 0


if __name__ == "__main__":
    sys.exit(main())
