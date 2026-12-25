from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

import requests

from research_agent.config import Settings
from research_agent.models import PaperRecord, PaperSummary


@dataclass(slots=True)
class LLMResult:
    summary: PaperSummary
    used_llm: bool
    error: str | None = None


class LLMClient:
    """Configurable LLM client with safe heuristic fallback.

    Supported providers:
    - none: heuristic only
    - ollama: local Ollama chat API (/api/chat)
    - openai_compatible: /v1/chat/completions style endpoint
    """

    def __init__(self, settings: Settings):
        self.settings = settings

    @property
    def enabled(self) -> bool:
        return self.settings.llm_provider not in {"", "none"}

    def summarize_paper(self, paper: PaperRecord, topics: list[str]) -> LLMResult:
        if not self.enabled:
            return LLMResult(summary=self._heuristic_summary(paper, topics), used_llm=False)

        prompt = self._build_prompt(paper, topics)
        try:
            if self.settings.llm_provider == "ollama":
                content = self._call_ollama(prompt)
            elif self.settings.llm_provider == "openai_compatible":
                content = self._call_openai_compatible(prompt)
            else:
                return LLMResult(
                    summary=self._heuristic_summary(paper, topics),
                    used_llm=False,
                    error=f"Unsupported LLM provider: {self.settings.llm_provider}",
                )
            parsed = self._parse_json_object(content)
            summary = self._summary_from_payload(parsed, paper, topics)
            summary.summary_source = "llm"
            return LLMResult(summary=summary, used_llm=True)
        except Exception as exc:  # noqa: BLE001 - fallback is intentional
            fallback = self._heuristic_summary(paper, topics)
            return LLMResult(summary=fallback, used_llm=False, error=str(exc))

    def _build_prompt(self, paper: PaperRecord, topics: list[str]) -> str:
        topics_text = ", ".join(topics)
        return f"""
You are a research assistant. Summarize the paper using ONLY the provided metadata/abstract.
Do not invent experimental results or limitations not supported by the text.
Return ONLY a JSON object with these keys:
- research_problem (string)
- proposed_approach (string)
- key_contributions (array of short strings)
- methodology (string)
- experimental_findings (string; say "Not stated in abstract/metadata" if unavailable)
- limitations (string; say "Not stated in abstract/metadata" if unavailable)
- relevance_explanation (string)
- short_summary (string, 2-3 sentences max)

User research interests: {topics_text}

Paper title: {paper.title}
Authors: {', '.join(paper.authors)}
Published: {paper.published}
Abstract: {paper.abstract}
""".strip()

    def _call_ollama(self, prompt: str) -> str:
        base = self.settings.llm_base_url or "http://localhost:11434"
        url = base.rstrip("/") + "/api/chat"
        model = self.settings.llm_model or "llama3.1:8b"
        resp = requests.post(
            url,
            json={
                "model": model,
                "messages": [{"role": "user", "content": prompt}],
                "stream": False,
                "format": "json",
            },
            timeout=self.settings.llm_timeout_seconds,
        )
        resp.raise_for_status()
        data = resp.json()
        return data.get("message", {}).get("content", "")

    def _call_openai_compatible(self, prompt: str) -> str:
        if not self.settings.llm_base_url:
            raise ValueError("LLM_BASE_URL is required for openai_compatible provider")
        url = self.settings.llm_base_url.rstrip("/") + "/chat/completions"
        model = self.settings.llm_model or "gpt-4o-mini"
        headers = {"Content-Type": "application/json"}
        if self.settings.llm_api_key:
            headers["Authorization"] = f"Bearer {self.settings.llm_api_key}"
        resp = requests.post(
            url,
            headers=headers,
            json={
                "model": model,
                "messages": [
                    {"role": "system", "content": "Return strict JSON only."},
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.2,
            },
            timeout=self.settings.llm_timeout_seconds,
        )
        resp.raise_for_status()
        data = resp.json()
        choices = data.get("choices", [])
        if not choices:
            raise ValueError("LLM response missing choices")
        return choices[0].get("message", {}).get("content", "")

    def _parse_json_object(self, content: str) -> dict[str, Any]:
        content = content.strip()
        if not content:
            raise ValueError("Empty LLM response")
        # Direct JSON
        try:
            obj = json.loads(content)
            if isinstance(obj, dict):
                return obj
        except Exception:
            pass
        # Extract first JSON object from wrapped text
        start = content.find("{")
        end = content.rfind("}")
        if start != -1 and end != -1 and end > start:
            obj = json.loads(content[start : end + 1])
            if isinstance(obj, dict):
                return obj
        raise ValueError("LLM response was not valid JSON")

    def _summary_from_payload(self, payload: dict[str, Any], paper: PaperRecord, topics: list[str]) -> PaperSummary:
        def as_str(key: str, default: str = "") -> str:
            val = payload.get(key, default)
            return str(val).strip() if val is not None else default

        def as_list(key: str) -> list[str]:
            val = payload.get(key, [])
            if isinstance(val, list):
                return [str(x).strip() for x in val if str(x).strip()]
            if isinstance(val, str) and val.strip():
                # split simple bullet/string formats
                parts = [p.strip("- ").strip() for p in val.replace("\n", ";").split(";")]
                return [p for p in parts if p]
            return []

        summary = PaperSummary(
            research_problem=as_str("research_problem"),
            proposed_approach=as_str("proposed_approach"),
            key_contributions=as_list("key_contributions"),
            methodology=as_str("methodology"),
            experimental_findings=as_str("experimental_findings", "Not stated in abstract/metadata"),
            limitations=as_str("limitations", "Not stated in abstract/metadata"),
            relevance_explanation=as_str("relevance_explanation"),
            short_summary=as_str("short_summary"),
        )
        # Fill gaps heuristically (without fabricating specifics)
        heuristic = self._heuristic_summary(paper, topics)
        if not summary.research_problem:
            summary.research_problem = heuristic.research_problem
        if not summary.proposed_approach:
            summary.proposed_approach = heuristic.proposed_approach
        if not summary.key_contributions:
            summary.key_contributions = heuristic.key_contributions
        if not summary.methodology:
            summary.methodology = heuristic.methodology
        if not summary.relevance_explanation:
            summary.relevance_explanation = heuristic.relevance_explanation
        if not summary.short_summary:
            summary.short_summary = heuristic.short_summary
        return summary

    def _heuristic_summary(self, paper: PaperRecord, topics: list[str]) -> PaperSummary:
        abstract = " ".join(paper.abstract.split())
        sentences = [s.strip() for s in abstract.replace("?", ".").replace("!", ".").split(".") if s.strip()]
        problem = sentences[0] if sentences else "Research problem not clearly stated in metadata."
        approach = sentences[1] if len(sentences) > 1 else "Proposed approach not clearly stated in abstract."
        method = self._extract_methodology(abstract)
        contributions = self._extract_contributions(sentences)
        relevance = self._relevance_explanation(paper, topics)
        short = " ".join(sentences[:2]).strip()
        if short:
            short = (short + ".")[:500]
        else:
            short = f"{paper.title} is relevant to the configured research interests based on title/abstract keywords."
        return PaperSummary(
            research_problem=problem[:600],
            proposed_approach=approach[:800],
            key_contributions=contributions,
            methodology=method,
            experimental_findings="Not stated in abstract/metadata.",
            limitations="Not stated in abstract/metadata.",
            relevance_explanation=relevance,
            short_summary=short,
            summary_source="heuristic",
        )

    def _extract_methodology(self, abstract: str) -> str:
        lower = abstract.lower()
        markers = [
            "we propose",
            "we present",
            "we introduce",
            "our method",
            "this paper proposes",
            "we develop",
            "framework",
            "approach",
        ]
        for marker in markers:
            idx = lower.find(marker)
            if idx != -1:
                snippet = abstract[idx : idx + 280].strip()
                return snippet[:400]
        return "Methodology details are limited in the available abstract/metadata."

    def _extract_contributions(self, sentences: list[str]) -> list[str]:
        contributions: list[str] = []
        cues = ("contribution", "propose", "present", "introduce", "novel", "improve", "achieve", "demonstrate")
        for sentence in sentences:
            low = sentence.lower()
            if any(cue in low for cue in cues):
                contributions.append(sentence[:220])
            if len(contributions) >= 3:
                break
        if not contributions and sentences:
            contributions = [sentences[0][:220]]
        return contributions[:3]

    def _relevance_explanation(self, paper: PaperRecord, topics: list[str]) -> str:
        if paper.matched_topics:
            return "Matched configured topics: " + ", ".join(paper.matched_topics[:5]) + "."
        if topics:
            return "Potentially related to configured interests based on retrieved query context; manual review recommended."
        return "No configured research topics were provided."
