"""Explanation generation service."""

from typing import List, Dict, Any
from dataclasses import dataclass

from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class StandardData:
    is_code: str
    title: str
    description: str = ""
    category: str = ""
    edition: str = ""
    technical_keywords: List[str] = None

    def __post_init__(self):
        if self.technical_keywords is None:
            self.technical_keywords = []


class ExplanationService:
    TEMPLATES = {
        "high_match": "Recommended because the standard's title and description closely match the specified {material} requirements. The standard covers {keywords}.",
        "medium_match": "Recommended because the standard is related to {material}. Verify the exact {grade_type} and applicable edition before use.",
        "low_match": "Related to {category} rather than the specific requirement. Review the standard's scope for applicability.",
        "keyword_match": "Matches on technical keywords: {keywords}. Confirm the standard's clauses address your specific requirements.",
        "category_match": "Standard belongs to the {category} category which is relevant to your requirement. Check the detailed specifications for exact compliance.",
    }

    def __init__(self):
        self.material_keywords = {
            "cement": ["cement", "opc", "ppc", "portland", "grade"],
            "steel": ["steel", "reinforcement", "rebar", "tmt", "ms", "structural"],
            "concrete": ["concrete", "rcc", "pcc", "mix", "grade"],
            "aggregate": ["aggregate", "sand", "coarse", "fine", "gravel"],
            "brick": ["brick", "block", "masonry", "clay", "fly ash"],
            "pipe": ["pipe", "piping", "pvc", "hdpe", "gi", "cpvc"],
            "wire": ["wire", "cable", "conductor", "insulation", "pvc", "xlpe"],
            "paint": ["paint", "coating", "primer", "enamel", "epoxy"],
            "waterproofing": ["waterproofing", "membrane", "damp proof", "sealant"],
            "admixture": ["admixture", "plasticizer", "superplasticizer", "accelerator", "retarder"],
        }

    def generate_explanation(self, requirement: str, standard: StandardData) -> str:
        req_lower = requirement.lower()
        standard_keywords = [k.lower() for k in standard.technical_keywords]
        material_type = self._identify_material(req_lower)
        matched_keywords = self._find_matching_keywords(req_lower, standard_keywords)
        match_quality = self._assess_match_quality(matched_keywords, standard_keywords, material_type)
        explanation = self._build_explanation(match_quality=match_quality, material=material_type or "the specified material", grade_type="grade/specification", category=standard.category or "the relevant category", keywords=", ".join(matched_keywords[:5]) if matched_keywords else "key technical terms", standard_title=standard.title, standard_code=standard.is_code)
        logger.debug("explanation_generated", standard_code=standard.is_code, match_quality=match_quality, matched_keywords=matched_keywords)
        return explanation

    def _identify_material(self, text: str) -> str:
        for material, keywords in self.material_keywords.items():
            if any(kw in text for kw in keywords):
                return material
        return ""

    def _find_matching_keywords(self, requirement: str, standard_keywords: List[str]) -> List[str]:
        matched = []
        for kw in standard_keywords:
            if kw in requirement:
                matched.append(kw)
        for kw in standard_keywords:
            if len(kw) > 3 and any(kw in word for word in requirement.split()):
                if kw not in matched:
                    matched.append(kw)
        return matched

    def _assess_match_quality(self, matched_keywords: List[str], standard_keywords: List[str], material_type: str) -> str:
        if not standard_keywords:
            return "low_match"
        overlap_ratio = len(matched_keywords) / len(standard_keywords) if standard_keywords else 0
        if overlap_ratio >= 0.5 or (material_type and material_type in " ".join(standard_keywords)):
            return "high_match"
        elif overlap_ratio >= 0.2:
            return "medium_match"
        else:
            return "low_match"

    def _build_explanation(self, match_quality: str, **kwargs) -> str:
        template = self.TEMPLATES.get(match_quality, self.TEMPLATES["low_match"])
        try:
            return template.format(**kwargs)
        except KeyError:
            return f"Recommended based on semantic similarity with {kwargs.get('standard_code', 'this standard')}. Please verify applicability."

    def generate_detailed_explanation(self, requirement: str, standard: StandardData, similarity_score: float) -> Dict[str, Any]:
        req_lower = requirement.lower()
        standard_keywords = [k.lower() for k in standard.technical_keywords]
        matched_keywords = self._find_matching_keywords(req_lower, standard_keywords)
        material_type = self._identify_material(req_lower)
        return {
            "summary": self.generate_explanation(requirement, standard),
            "similarity_score": round(similarity_score, 4),
            "matched_keywords": matched_keywords,
            "material_type": material_type,
            "standard_keywords": standard_keywords,
            "match_factors": {
                "keyword_overlap": len(matched_keywords),
                "total_standard_keywords": len(standard_keywords),
                "material_match": bool(material_type and material_type in " ".join(standard_keywords))
            }
        }


explanation_service = ExplanationService()