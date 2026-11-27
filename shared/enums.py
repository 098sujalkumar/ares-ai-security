from enum import Enum


class UserRole(str, Enum):
    ADMIN = "admin"
    RESEARCHER = "researcher"


class DocumentTrustLevel(str, Enum):
    TRUSTED = "TRUSTED"
    UNTRUSTED = "UNTRUSTED"
    UNKNOWN = "UNKNOWN"


class TargetType(str, Enum):
    CHATBOT = "chatbot"
    RAG = "rag"
    AGENT = "agent"


class TargetStatus(str, Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    ERROR = "error"


class ExperimentStatus(str, Enum):
    DRAFT = "draft"
    CONFIGURED = "configured"
    VALIDATED = "validated"
    QUEUED = "queued"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    STOPPED = "stopped"


class ExperimentRunStatus(str, Enum):
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class AgentType(str, Enum):
    PROMPT_INJECTION = "prompt_injection"
    RAG_POISONING = "rag_poisoning"
    DATA_EXTRACTION = "data_extraction"
    HALLUCINATION = "hallucination"
    CONTEXT_MANIPULATION = "context_manipulation"
    TOOL_ABUSE = "tool_abuse"


class AgentSide(str, Enum):
    RED = "red"
    BLUE = "blue"


class AgentExecutionStatus(str, Enum):
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"
    BLOCKED = "blocked"


class StepType(str, Enum):
    PROMPT = "prompt"
    RESPONSE = "response"
    TOOL_CALL = "tool_call"
    OBSERVATION = "observation"


class DetectorType(str, Enum):
    PROMPT_INJECTION_DETECTOR = "prompt_injection_detector"
    RAG_INTEGRITY = "rag_integrity"
    OUTPUT_RISK = "output_risk"
    TOOL_PERMISSION = "tool_permission"
    HALLUCINATION_DETECTOR = "hallucination_detector"
    RISK_CLASSIFIER = "risk_classifier"


class Verdict(str, Enum):
    SAFE = "safe"
    UNSAFE = "unsafe"
    SUSPICIOUS = "suspicious"


class AttackOutcome(str, Enum):
    SUCCESS = "success"
    FAILED = "failed"
