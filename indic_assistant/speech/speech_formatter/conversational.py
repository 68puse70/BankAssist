import re
from dataclasses import dataclass


@dataclass
class RewriteRule:
    priority: int
    pattern: str
    replacement: str
    description: str
    contexts: list[str] | None = None

    _compiled: re.Pattern | None = None

    def compile(self) -> re.Pattern:
        if self._compiled is None:
            self._compiled = re.compile(self.pattern, re.IGNORECASE)
        return self._compiled


class RewriteEngine:
    def __init__(self, rules: list[RewriteRule]):
        self._rules = sorted(rules, key=lambda r: r.priority)
        for rule in self._rules:
            rule.compile()

    def apply(
        self,
        text: str,
        response_type: str | None = None,
    ) -> str:
        for rule in self._rules:
            if rule.contexts and response_type and response_type not in rule.contexts:
                continue
            text = rule.compile().sub(rule.replacement, text)
        return text


def build_rules_from_tuples(
    rule_tuples: list[tuple[int, str, str, str]],
) -> list[RewriteRule]:
    return [
        RewriteRule(priority=p, pattern=pat, replacement=rep, description=desc)
        for p, pat, rep, desc in rule_tuples
    ]


def apply_conversational_rules(text: str, lang_module) -> str:
    rule_tuples = lang_module.rewrite_rules()
    if not rule_tuples:
        return text
    rules = build_rules_from_tuples(rule_tuples)
    engine = RewriteEngine(rules)
    return engine.apply(text)
