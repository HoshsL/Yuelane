export type SpanRole = "main" | "modifier" | "connector";

export interface SyntaxSpan {
  start: number;
  end: number;
  role: SpanRole;
  label: string;
  explanation: string;
}

export interface SyntaxClause {
  id: string;
  text: string;
  label: string;
  start: number;
  end: number;
  depth: number;
  parent_id: string | null;
}

export interface DependencyNode {
  id: string;
  label: string;
  role: SpanRole;
  detail: string;
  children: DependencyNode[];
}

export interface GrammarNote {
  role: SpanRole;
  label: string;
  explanation: string;
  evidence: string;
}

export interface SyntaxSentenceAnalysis {
  id: string;
  sentence: string;
  main_clause: string;
  spans: SyntaxSpan[];
  clauses: SyntaxClause[];
  dependencies: DependencyNode[];
  grammar_notes: GrammarNote[];
}

export interface SyntaxAnalysis {
  id: string;
  sentence: string;
  main_clause: string;
  translation: string | null;
  ai_explanation?: string | null;
  spans: SyntaxSpan[];
  clauses: SyntaxClause[];
  dependencies: DependencyNode[];
  grammar_notes: GrammarNote[];
  sentences: SyntaxSentenceAnalysis[];
  provider: string;
  analysis_mode: string;
  generated: boolean;
  cached: boolean;
  confidence: number;
}

export interface MirrorMapping {
  paragraph_index: number;
  sentence_id: string;
  source: string;
  simplified: string;
  numeric_facts: string[];
  explanation: string | null;
}

export interface MirrorAnalysis {
  id: string;
  title: string;
  target_level: "A2" | "B1" | "B2";
  original: string;
  simplified: string;
  mappings: MirrorMapping[];
  explanation: string | null;
  explanation_status: string;
  fact_check: {
    numbers_preserved: boolean;
    sentences_covered: boolean;
    source_sentence_count: number;
    mapped_sentence_count: number;
    source_numbers: string[];
    simplified_numbers: string[];
  };
  provider: string;
  generated: boolean;
  cached: boolean;
  warning: string | null;
}
