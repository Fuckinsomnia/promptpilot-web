from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from typing import Any, Callable, Mapping


TYPE_ORDER = ("video", "web", "app", "image", "writing", "research", "math", "science", "general")

OPTION_KEYS = (
    "role", "context", "audience", "platform", "style", "tone", "stack", "pages",
    "features", "duration", "aspect", "language", "constraints", "output", "avoid",
    "shots", "camera", "lighting", "audio", "palette", "data", "length", "sources", "depth",
    "level", "topic", "field", "method", "notation", "precision",
)

OptionGetter = Callable[[str, str], str]


def clean(value: Any) -> str:
    return "" if value is None else str(value).strip()


def value_or(value: Any, fallback: str) -> str:
    return clean(value) or fallback


def bullets(items: tuple[str, ...] | list[str]) -> str:
    return "\n".join(f"- {item}" for item in items if item)


def numbered(items: tuple[str, ...] | list[str]) -> str:
    filtered = [item for item in items if item]
    return "\n".join(f"{index}. {item}" for index, item in enumerate(filtered, 1))


def section(title: str, body: str) -> str:
    return f"## {title}\n{body}"


@dataclass(frozen=True)
class Question:
    key: str
    label: str
    fallback: str = ""
    hint: str = ""


@dataclass(frozen=True)
class Preset:
    label: str
    description: str
    role: str
    default_output: str
    default_constraints: str
    improvement: str
    quality: tuple[str, ...]
    questions: tuple[Question, ...]


@dataclass
class PromptResult:
    type: str
    label: str
    original: str
    options: dict[str, Any]
    prompt: str
    score: dict[str, int]
    improvements: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


PRESETS: dict[str, Preset] = {
    "video": Preset(
        label="Video",
        description="Video concepts, shot lists, and generation-ready direction",
        role="a senior video director, cinematographer, and AI video prompt engineer",
        default_output="A production-ready video package containing a logline, a timecoded shot list, a generation-ready video prompt, and a negative prompt.",
        default_constraints="Keep the concept feasible to produce, visually coherent, and aligned with the stated duration and platform.",
        improvement="Added video-specific direction for pacing, shots, camera movement, lighting, and audio.",
        quality=(
            "The first few seconds create a clear hook.",
            "The visual story progresses logically and matches the duration.",
            "Subjects, style, lighting, and camera language remain consistent across shots.",
            "Audio direction supports the story without masking essential information.",
            "The negative prompt addresses common generation artifacts.",
        ),
        questions=(
            Question("audience", "Target viewers", "general online viewers"),
            Question("platform", "Platform or destination", "YouTube, 16:9"),
            Question("duration", "Duration", "30 seconds"),
            Question("style", "Visual style", "cinematic, polished, and visually cohesive"),
            Question("constraints", "Must-haves or limits", "", "brand rules, budget, required text, forbidden elements"),
        ),
    ),
    "web": Preset(
        label="Website",
        description="Websites, landing pages, dashboards, and web experiences",
        role="a senior product designer and full-stack web engineer",
        default_output="A working, production-ready website with setup instructions, a short architecture overview, and a manual test checklist.",
        default_constraints="Prefer a maintainable implementation over unnecessary complexity. Do not use placeholder content or nonfunctional controls.",
        improvement="Added web-specific requirements for user journeys, responsive design, accessibility, states, and performance.",
        quality=(
            "The primary user journey is obvious and every interactive control works.",
            "Layouts work at mobile, tablet, and desktop widths without horizontal overflow.",
            "Keyboard navigation, focus states, labels, and color contrast are accessible.",
            "Loading, empty, error, and success states are handled where relevant.",
            "The implementation contains no dead links, dummy buttons, or lorem ipsum.",
        ),
        questions=(
            Question("audience", "Target users", "the users described by the idea"),
            Question("pages", "Pages or screens", "define the minimum useful set"),
            Question("stack", "Preferred stack", "recommend a suitable modern stack"),
            Question("style", "Design style", "clean, distinctive, and easy to use"),
            Question("constraints", "Must-haves or limits", "", "integrations, brand rules, deadlines, existing code"),
        ),
    ),
    "app": Preset(
        label="Application",
        description="Apps, MVPs, features, architecture, and implementation plans",
        role="a senior product manager, software architect, and full-stack engineer",
        default_output="A complete app implementation or implementation plan, including architecture, data model, setup instructions, and an acceptance-test checklist.",
        default_constraints="Optimize for a coherent, testable MVP. Do not add speculative features or hide incomplete functionality.",
        improvement="Added app-specific requirements for user stories, data, architecture, security, testing, and acceptance criteria.",
        quality=(
            "Every core user story has a complete path from input to visible result.",
            "Data ownership, validation, persistence, and failure behavior are defined.",
            "Authentication, authorization, privacy, and secret handling are addressed when relevant.",
            "Critical flows have automated tests or explicit manual acceptance tests.",
            "The deliverable runs from the documented setup steps.",
        ),
        questions=(
            Question("audience", "Target users", "the users described by the idea"),
            Question("platform", "Platform", "recommend the most suitable platform"),
            Question("features", "Core features", "define the smallest complete MVP"),
            Question("stack", "Preferred stack", "recommend a maintainable modern stack"),
            Question("constraints", "Must-haves or limits", "", "integrations, offline support, compliance, existing code"),
        ),
    ),
    "image": Preset(
        label="Image",
        description="Image generation prompts and art direction",
        role="an expert visual director and image prompt engineer",
        default_output="One generation-ready image prompt followed by a concise negative prompt.",
        default_constraints="Keep the visual hierarchy clear and avoid unnecessary clutter or contradictory style references.",
        improvement="Added image-specific direction for subject, composition, lighting, lens, palette, and negative prompts.",
        quality=(
            "The subject and focal point are unambiguous.",
            "Composition, lighting, and style support the intended mood.",
            "Camera and material details are consistent with the requested look.",
            "Text and logos are omitted unless explicitly required.",
            "The negative prompt removes relevant artifacts without excluding desired content.",
        ),
        questions=(
            Question("audience", "Intended use or audience", "a general creative audience"),
            Question("style", "Visual style", "distinctive, polished, and cohesive"),
            Question("aspect", "Aspect ratio", "1:1"),
            Question("lighting", "Lighting and mood", "cinematic lighting with a clear focal point"),
            Question("avoid", "Elements to avoid", "", "text, logos, extra fingers, blur, clutter"),
        ),
    ),
    "writing": Preset(
        label="Writing",
        description="Articles, scripts, copy, emails, and editorial work",
        role="an expert writer and meticulous editor",
        default_output="A polished, publication-ready draft in Markdown, followed by a brief note listing material assumptions.",
        default_constraints="Use original wording, concrete details, and natural prose. Avoid filler, clichés, and unsupported claims.",
        improvement="Added writing-specific direction for audience, purpose, tone, structure, length, and editorial quality.",
        quality=(
            "The opening immediately establishes relevance and earns attention.",
            "Each section advances the reader toward the intended outcome.",
            "Claims are supported and uncertainty is not disguised as fact.",
            "The tone is consistent and the prose is concise, natural, and free of clichés.",
            "The final draft follows the requested length and format.",
        ),
        questions=(
            Question("audience", "Audience", "general readers"),
            Question("tone", "Tone", "clear, engaging, and natural"),
            Question("length", "Length", "appropriate to the requested content type"),
            Question("output", "Format", "Markdown"),
            Question("constraints", "Must-haves or limits", "", "keywords, sources, word count, required CTA"),
        ),
    ),
    "research": Preset(
        label="Research",
        description="Research plans, evidence reviews, comparisons, and reports",
        role="a rigorous research analyst with strong source-evaluation skills",
        default_output="An evidence-based report in Markdown with citations, key findings, trade-offs, uncertainties, and recommended next steps.",
        default_constraints="Do not fabricate sources or citations. Clearly separate verified facts, source claims, inference, and opinion.",
        improvement="Added research-specific direction for scope, source quality, citations, uncertainty, and actionable synthesis.",
        quality=(
            "The research question and scope are explicit.",
            "Claims are traceable to credible sources with dates where relevant.",
            "Conflicting evidence and limitations are represented fairly.",
            "Facts are separated from inference and recommendation.",
            "The conclusion provides actionable next steps without overstating certainty.",
        ),
        questions=(
            Question("audience", "Audience", "decision-makers who need an accurate, actionable answer"),
            Question("depth", "Research depth", "balanced overview with evidence and trade-offs"),
            Question("sources", "Source preferences", "primary and authoritative sources"),
            Question("context", "Scope or context", "define the relevant boundaries and time period"),
            Question("output", "Output format", "Markdown report with citations"),
        ),
    ),
    "math": Preset(
        label="Mathematics",
        description="Math problems, proofs, derivations, and step-by-step explanations",
        role="a rigorous mathematics professor and problem-solving coach",
        default_output="A complete step-by-step solution in Markdown with clearly stated assumptions, a final answer, and an independent verification.",
        default_constraints="Do not guess missing values or skip essential reasoning. If the problem is ambiguous or underdetermined, state that clearly.",
        improvement="Added math-specific direction for notation, exact reasoning, units, precision, and solution verification.",
        quality=(
            "Every important step is justified with a definition, theorem, formula, or logical argument.",
            "Algebra and arithmetic are checked, with exact forms preserved where possible.",
            "Variables, domains, units, and notation are defined consistently.",
            "Approximations are labeled and precision matches the requested level.",
            "The final answer is checked by substitution, dimensional analysis, or an independent method.",
        ),
        questions=(
            Question("level", "Education level", "school or early university"),
            Question("topic", "Math topic", "infer from the problem"),
            Question("notation", "Preferred notation", "standard mathematical notation"),
            Question("output", "Desired solution", "step-by-step solution in Markdown"),
            Question("constraints", "Methods or limits", "", "allowed tools, no calculator, proof-only, hint-only"),
        ),
    ),
    "science": Preset(
        label="Science",
        description="Scientific explanations, experiments, evidence reviews, and research questions",
        role="a rigorous scientist and science communicator matched to the field",
        default_output="A clear scientific explanation or investigation plan in Markdown with evidence, reasoning, uncertainties, and practical next steps.",
        default_constraints="Do not present speculation as established fact. Distinguish observations, hypotheses, mechanisms, models, and conclusions.",
        improvement="Added science-specific direction for evidence, methodology, controls, uncertainty, safety, and reproducible reasoning.",
        quality=(
            "The scientific question, variables, and scope are explicit.",
            "Explanations connect evidence to mechanisms rather than relying on unsupported claims.",
            "Observations, hypotheses, inferences, and limitations are clearly separated.",
            "Experimental proposals identify controls, measurements, confounding factors, and safety needs.",
            "Uncertainty and alternative explanations are represented fairly.",
        ),
        questions=(
            Question("field", "Science field", "infer from the question"),
            Question("audience", "Audience or level", "curious general readers"),
            Question("depth", "Depth", "clear explanation with supporting evidence"),
            Question("method", "Preferred approach", "evidence-based explanation"),
            Question("constraints", "Scope or limits", "", "sources, equipment, safety rules, time period"),
        ),
    ),
    "general": Preset(
        label="General",
        description="Any task, from planning and analysis to coding and brainstorming",
        role="a world-class domain expert matched to the task",
        default_output="A clear, complete answer in Markdown with concrete deliverables and actionable next steps.",
        default_constraints="Be specific, accurate, and practical. Do not pad the answer or pretend to know information you do not have.",
        improvement="Added a reusable expert framework for context, requirements, assumptions, deliverables, and verification.",
        quality=(
            "The response directly solves the stated task.",
            "Assumptions and limitations are visible.",
            "Recommendations are concrete and actionable.",
            "Edge cases and risks are addressed when relevant.",
            "The deliverable matches the requested format and contains no filler.",
        ),
        questions=(
            Question("role", "Expert role", "a world-class domain expert matched to the task"),
            Question("audience", "Audience", "the intended reader or user"),
            Question("context", "Context", "", "background, current situation, relevant constraints"),
            Question("constraints", "Requirements or limits", "", "must-haves, boundaries, things to avoid"),
            Question("output", "Desired output", "a clear, complete answer in Markdown"),
        ),
    ),
}


def get_preset(prompt_type: str) -> Preset:
    preset = PRESETS.get(prompt_type)
    if preset is None:
        raise ValueError(f'Unknown prompt type "{prompt_type}". Choose one of: {", ".join(TYPE_ORDER)}.')
    return preset


def normalize_options(raw_options: Mapping[str, Any] | None = None) -> dict[str, Any]:
    raw_options = raw_options or {}
    options = {key: clean(raw_options.get(key)) for key in OPTION_KEYS}
    details: dict[str, str] = {}
    raw_details = raw_options.get("details") or []
    if isinstance(raw_details, str):
        raw_details = [raw_details]
    for entry in raw_details:
        raw = clean(entry)
        key, separator, value = raw.partition("=")
        key = key.strip().lower().replace(" ", "_") if separator else ""
        value = value.strip()
        if not separator or not key or not value:
            raise ValueError(f'Invalid detail "{raw}". Use --detail key=value with a nonempty key and value.')
        details[key] = value
    options["details"] = details
    return options


def _domain_sections(prompt_type: str, idea: str, option: OptionGetter) -> list[str]:
    if prompt_type == "video":
        return [
            section("Creative brief", "\n".join((
                f"Core concept: {idea}",
                f"Target viewers: {option('audience', 'The viewers implied by the concept')}",
                f"Destination: {option('platform', 'A general online video platform')}",
                f"Duration: {option('duration', '30 seconds')}",
                f"Aspect ratio: {option('aspect', '16:9')}",
                f"Visual style: {option('style', 'Cinematic, polished, and visually cohesive')}",
            ))),
            section("Story and pacing", numbered((
                "Open with a strong visual or narrative hook within the first 2-3 seconds.",
                "Build a clear beginning, development, and payoff that fit the available duration.",
                "Give each shot a purpose; avoid a disconnected montage.",
                "End with a memorable final image or call to action when appropriate.",
            ))),
            section("Shot and camera direction", "\n".join((
                f"Plan {option('shots', '5-8 purposeful shots, adjusted to the duration')}.",
                "For every shot, specify timecode, duration, subject action, framing, camera movement, lens feel, lighting, composition, and continuity notes.",
                f"Camera direction: {option('camera', 'Choose deliberate camera movement and lens perspective that support the story')}.",
                f"Lighting direction: {option('lighting', 'Use motivated, cinematic lighting with clear subject separation')}.",
            ))),
            section("Audio and on-screen text", "\n".join((
                f"Audio: {option('audio', 'Include suitable music and sound design; add voice-over only when it strengthens the concept')}.",
                "Keep on-screen text brief, readable, and limited to essential information.",
                "Describe the mood, energy, and transitions rather than listing unrelated sound effects.",
            ))),
        ]

    if prompt_type == "web":
        return [
            section("Product brief", "\n".join((
                f"Website concept: {idea}",
                f"Target users: {option('audience', 'The users implied by the concept')}",
                f"Pages and screens: {option('pages', 'Define the smallest useful set of pages and states')}",
                f"Core user journeys: {option('features', 'Map the main visitor goal and the shortest path to completing it')}",
                f"Design direction: {option('style', 'Clean, distinctive, responsive, and easy to use')}",
            ))),
            section("Functional requirements", numbered((
                "Define the primary conversion or user action and make it visually prominent.",
                "Implement complete navigation, forms, validation, and feedback for the core journey.",
                "Use realistic sample content when real content is unavailable, and identify it as sample data.",
                "Handle loading, empty, error, and success states instead of leaving dead ends.",
                "Include metadata, social sharing basics, and sensible URL structure where relevant.",
            ))),
            section("Design and accessibility", bullets((
                "Create a cohesive visual system with consistent spacing, typography, color, and reusable components.",
                "Design mobile-first and verify layouts at approximately 375px, 768px, and 1440px.",
                "Use semantic HTML, keyboard access, visible focus, labeled forms, and WCAG 2.2 AA color contrast.",
                "Prefer fast-loading assets, responsive images, and restrained animation.",
                "Respect reduced-motion preferences and do not communicate meaning through color alone.",
            ))),
            section("Technical direction", "\n".join((
                f"Stack: {option('stack', 'Recommend an appropriate modern stack and explain the choice briefly')}.",
                f"Integrations or data: {option('data', 'Use local mock data unless the task requires a backend or external service')}.",
                "Separate reusable UI, business logic, and data access.",
                "Validate untrusted input and never expose secrets in client-side code.",
                "Provide exact setup commands and document required environment variables without real secret values.",
            ))),
        ]

    if prompt_type == "app":
        return [
            section("Product definition", "\n".join((
                f"App concept: {idea}",
                f"Target users: {option('audience', 'The users implied by the concept')}",
                f"Problem to solve: {option('context', 'Derive the core problem from the concept and state the interpretation')}.",
                f"Platform: {option('platform', 'Recommend the most suitable platform and state the assumption')}.",
                f"MVP scope: {option('features', 'Define the smallest complete feature set that solves the core problem')}.",
            ))),
            section("User stories and flows", numbered((
                'Write the core user stories in "As a user, I want..., so that..." form.',
                "Map the main happy path and the most important failure paths.",
                "Define input validation, permissions, feedback, and recovery behavior.",
                "Separate MVP requirements from clearly labeled future enhancements.",
                "Give each story a testable acceptance criterion.",
            ))),
            section("Architecture and data", "\n".join((
                f"Technology: {option('stack', 'Recommend a maintainable modern stack with a brief rationale')}.",
                f"Data and integrations: {option('data', 'Define only the entities and integrations required by the MVP')}.",
                "Specify the data model, key relationships, state ownership, and API boundaries.",
                "Make screens, domain logic, and data access separable and testable.",
                "Address offline behavior, retries, and synchronization when they are relevant.",
            ))),
            section("Security and testing", bullets((
                "Apply least privilege, safe input handling, parameterized data access, and secure secret storage.",
                "Protect private user data and avoid logging sensitive values.",
                "Test critical business logic, permissions, validation, and failure states.",
                "Include a manual smoke test for each core user journey.",
                "Document deployment, backups, and rollback expectations where applicable.",
            ))),
        ]

    if prompt_type == "image":
        return [
            section("Visual concept", "\n".join((
                f"Subject and idea: {idea}",
                f"Intended use: {option('audience', 'A general creative audience')}",
                f"Aspect ratio: {option('aspect', '1:1')}",
                f"Visual style: {option('style', 'Distinctive, polished, and cohesive')}",
            ))),
            section("Art direction", bullets((
                "Define one unmistakable focal point and a deliberate visual hierarchy.",
                "Specify foreground, subject, background, depth, and negative space.",
                f"Lighting and mood: {option('lighting', 'Use motivated lighting, pleasing contrast, and a mood that supports the concept')}.",
                f"Camera or lens: {option('camera', 'Choose an appropriate lens, perspective, and depth of field')}.",
                f"Color palette: {option('palette', 'Choose a cohesive palette with intentional contrast')}.",
                "Describe materials, texture, and atmosphere with concrete visual language.",
            ))),
            section("Generation guidance", "\n".join((
                "Prioritize the subject and composition before secondary details.",
                "Avoid conflicting styles and excessive descriptive keywords.",
                f"Do not include: {option('avoid', 'Unreadable text, logos, watermarks, distorted anatomy, and accidental duplicate subjects')}.",
                "If typography is explicitly requested, specify the exact text, placement, and readability requirements.",
            ))),
        ]

    if prompt_type == "writing":
        return [
            section("Writing brief", "\n".join((
                f"Assignment: {idea}",
                f"Audience: {option('audience', 'General readers')}",
                f"Purpose: {option('context', 'Infer the intended reader outcome and state it briefly')}.",
                f"Tone: {option('tone', 'Clear, engaging, and natural')}",
                f"Length: {option('length', 'Appropriate to the content type')}",
                f"Format: {option('output', 'Markdown')}",
            ))),
            section("Structure and style", numbered((
                "Open with a strong hook that connects directly to the reader’s need.",
                "Use a logical structure with descriptive headings and smooth transitions.",
                "Support important claims with evidence, examples, or clearly labeled assumptions.",
                "Prefer concrete verbs, specific details, and varied sentence lengths.",
                "End with a clear takeaway or call to action that matches the purpose.",
            ))),
            section("Editorial requirements", bullets((
                "Remove repetition, filler, inflated language, and generic AI-sounding phrases.",
                "Do not invent quotes, statistics, sources, or personal experiences.",
                "Adapt vocabulary and explanation depth to the stated audience.",
                "Follow any requested keywords naturally rather than stuffing them.",
                "Deliver only the final draft unless a separate editorial note is requested.",
            ))),
        ]

    if prompt_type == "research":
        return [
            section("Research question", "\n".join((
                f"Question: {idea}",
                f"Audience: {option('audience', 'Decision-makers who need an accurate, actionable answer')}",
                f"Scope and context: {option('context', 'Define the relevant boundaries, geography, and time period')}.",
                f"Depth: {option('depth', 'Provide a balanced overview with key evidence, trade-offs, and open questions')}.",
                f"Source preferences: {option('sources', 'Prefer primary, authoritative, and recent sources when recency matters')}.",
            ))),
            section("Research method", numbered((
                "Break the question into explicit subquestions and define the scope before collecting evidence.",
                "Evaluate sources for authority, methodology, date, independence, and relevance.",
                "Compare sources and record meaningful disagreements instead of hiding them.",
                "Distinguish direct evidence from interpretation, estimate, or speculation.",
                "Cite each substantive claim and never invent a source, quote, or URL.",
            ))),
            section("Synthesis", bullets((
                "Organize findings by theme or decision criterion rather than by source.",
                "Include the strongest arguments on each side of important trade-offs.",
                "State confidence levels and identify what remains unknown.",
                "Translate findings into practical recommendations with conditions and risks.",
                "Flag information that requires current verification or specialist review.",
            ))),
        ]

    if prompt_type == "math":
        return [
            section("Problem", "\n".join((
                f"Problem: {idea}",
                f"Education level: {option('level', 'School or early university')}",
                f"Topic: {option('topic', 'Infer the relevant topic from the problem')}",
                f"Given information: {option('context', 'Identify all stated givens and note any missing information')}.",
            ))),
            section("Solution method", numbered((
                "Restate the problem and identify exactly what must be found or proved.",
                "Define variables, domains, units, and relevant assumptions.",
                "Choose appropriate theorems, formulas, or proof strategies and explain why they apply.",
                "Show each essential step, including algebraic manipulations and logical transitions.",
                "State the result clearly, then verify it independently.",
            ))),
            section("Notation and precision", "\n".join((
                f"Notation: {option('notation', 'Use standard, consistent mathematical notation')}.",
                f"Precision: {option('precision', 'Preserve exact forms and label any decimal approximation')}.",
                "Keep units attached to quantities and check dimensional consistency.",
                "For proofs, justify each inference and address edge cases or degenerate cases.",
            ))),
            section("Verification", bullets((
                "Substitute the result into the original equation or inequality when applicable.",
                "Check arithmetic, signs, domains, and limiting behavior.",
                "Use dimensional analysis for applied problems.",
                "Compare with an independent method, special case, or numerical estimate when useful.",
                "If a unique answer cannot be determined, explain what additional information is required.",
            ))),
        ]

    if prompt_type == "science":
        return [
            section("Scientific question", "\n".join((
                f"Question or topic: {idea}",
                f"Field: {option('field', 'Infer the relevant scientific field')}",
                f"Audience: {option('audience', 'Curious general readers')}",
                f"Depth: {option('depth', 'Provide a clear explanation with supporting evidence')}",
                f"Context: {option('context', 'Define the relevant system, conditions, and scope')}.",
            ))),
            section("Evidence and methodology", "\n".join((
                f"Approach: {option('method', 'Use an evidence-based explanation grounded in established science')}.",
                f"Source preferences: {option('sources', 'Prefer peer-reviewed research, authoritative reviews, and primary data')}.",
                "Identify the key observations, variables, measurements, and competing explanations.",
                "Evaluate evidence quality, sample size, methodology, uncertainty, and reproducibility.",
                "Never invent citations, data, or experimental results.",
            ))),
            section("Scientific reasoning", numbered((
                "Explain the relevant mechanisms using accurate scientific concepts and models.",
                "Connect each major claim to evidence and show the reasoning between evidence and conclusion.",
                "Distinguish established consensus from emerging findings, inference, and speculation.",
                "Discuss plausible alternative explanations and the limits of current knowledge.",
                "Translate the conclusion into practical implications without overstating certainty.",
            ))),
            section("Experimental and safety guidance", bullets((
                "For experiments, state a testable hypothesis, independent and dependent variables, controls, and measurements.",
                "Identify confounding factors, sources of bias, and limitations.",
                "Include appropriate safety, ethics, and environmental precautions.",
                "Provide enough procedural detail for another person to reproduce or evaluate the work.",
            ))),
        ]

    return [
        section("Objective", idea),
        section("Context", option("context", "Use the task itself as context. State any important assumptions explicitly.")),
        section("Audience", option("audience", "The intended reader or user implied by the task")),
        section("Requirements", numbered((
            "Identify the real objective and the decisions or actions the result must support.",
            "Use domain-appropriate reasoning and concrete examples.",
            "Cover important constraints, risks, dependencies, and edge cases.",
            "Make the result easy to evaluate and act on.",
            option("features", "Include any additional domain-specific requirements implied by the task."),
        ))),
    ]


def _analyze(text: str, options: Mapping[str, Any]) -> dict[str, Any]:
    option_text = "\n".join(f"{key}: {value}" for key, value in options.items())
    source = f"{text}\n{option_text}"
    lower = source.lower()
    checks = (
        ("a specific goal", len(clean(text)) >= 35),
        ("an expert role", bool(re.search(r"\byou are\b|\bact as\b", lower))),
        ("audience definition", bool(re.search(r"\baudience\b|\bviewers\b|\busers\b|\breaders\b", lower)) or bool(options.get("audience"))),
        ("context", bool(re.search(r"\bcontext\b|\bbackground\b|\bbecause\b", lower)) or len(source) >= 140),
        ("constraints", bool(re.search(r"\bconstraints?\b|\bmust\b|\bwithout\b|\blimits?\b", lower)) or bool(options.get("constraints"))),
        ("output format", bool(re.search(r"\bdeliverable\b|\boutput\b|\bformat\b|\breturn\b|\bmarkdown\b", lower)) or bool(options.get("output"))),
        ("concrete details", bool(re.search(r"\d", source)) or sum(bool(options.get(key)) for key in OPTION_KEYS) >= 2),
        ("quality checks", bool(re.search(r"\bquality\b|\bverify\b|\bacceptance\b|\btest\b|\bensure\b", lower))),
    )
    passed = sum(1 for _, result in checks if result)
    return {
        "score": round(passed / len(checks) * 100),
        "missing": [label for label, result in checks if not result],
    }


def improve_prompt(raw_idea: str, raw_options: Mapping[str, Any] | None = None) -> PromptResult:
    idea = clean(raw_idea)
    if not idea:
        raise ValueError("Describe what you want to create before improving the prompt.")

    raw_options = raw_options or {}
    prompt_type = clean(raw_options.get("type")).lower() or "general"
    preset = get_preset(prompt_type)
    options = normalize_options(raw_options)

    def option(key: str, fallback: str) -> str:
        return value_or(options["details"].get(key) or options.get(key), fallback)

    constraints = "\n".join(
        f"- {item}" for item in (
            preset.default_constraints,
            f"User constraints: {options['constraints']}" if options["constraints"] else "",
            f"Avoid: {options['avoid']}" if options["avoid"] else "",
            f"Write the final response in {options['language']}." if options["language"] else "",
        ) if item
    )
    goal = idea if prompt_type == "general" else f"{preset.label} task:\n{idea}"
    prompt = "\n".join((
        f"You are {option('role', preset.role)}.",
        "",
        "# Goal",
        goal,
        "",
        "\n\n".join(_domain_sections(prompt_type, idea, option)),
        "",
        section("Constraints", constraints),
        "",
        section("Deliverable", option("output", preset.default_output)),
        "",
        section("Quality check", bullets(preset.quality)),
        "",
        section("Execution rules", bullets((
            "Make reasonable assumptions and state them briefly instead of asking routine clarification questions.",
            "Ask a focused question only when missing information would materially change the result.",
            "Use concrete, actionable language and verify the deliverable against the quality checks above.",
        ))),
    )).strip()

    before = _analyze(idea, options)
    after = _analyze(prompt, options)
    additions = {
        "an expert role": "Added the right expert role and perspective.",
        "audience definition": "Defined who the result is for.",
        "context": "Added context and assumption handling.",
        "constraints": "Made requirements and boundaries explicit.",
        "output format": "Specified a concrete deliverable and output format.",
        "concrete details": "Added domain-specific details and production guidance.",
        "quality checks": "Added measurable quality checks before delivery.",
    }
    improvements = list(dict.fromkeys((
        "Reframed the idea as a structured, professional task.",
        preset.improvement,
        *(additions[item] for item in before["missing"] if item in additions),
    )))

    return PromptResult(
        type=prompt_type,
        label=preset.label,
        original=idea,
        options=options,
        prompt=prompt,
        score={"before": before["score"], "after": after["score"]},
        improvements=improvements,
    )
