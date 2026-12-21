export type ExtractionStatus = 'extracted' | 'ocr_required' | 'empty';

export type ScoreBand = 'strong' | 'developing' | 'needs_improvement';

export type CriterionKey =
  | 'structure'
  | 'skills'
  | 'projects'
  | 'experience'
  | 'education'
  | 'certifications'
  | 'content_quality';

export type SuggestionPriority = 'high' | 'medium' | 'low';

export interface ResumeOut {
  id: string;
  original_filename: string;
  mime_type: string;
  file_size_bytes: number;
  content_hash: string | null;
  uploaded_at: string;
}

export interface ResumeListResponse {
  items: ResumeOut[];
  total: number;
}

export interface ResumeDeleteResponse {
  id: string;
  message: string;
}

export interface ResumeExtractionResponse {
  resume_id: string;
  extraction_status: ExtractionStatus;
  extracted_char_count: number;
  extracted_at: string | null;
  message: string;
}

export interface ExtractedSkillOut {
  skill_id: number;
  name: string;
  normalized_name: string;
  category: string;
  confidence_score: number;
  match_method: string;
  matched_terms: string[];
  explanation: string;
  extracted_at: string;
}

export interface ResumeSkillExtractionResponse {
  resume_id: string;
  total_skills: number;
  categories_summary: Record<string, number>;
  skills: ExtractedSkillOut[];
  extracted_at: string;
}

export interface ResumeSkillListResponse {
  resume_id: string;
  total_skills: number;
  categories_summary: Record<string, number>;
  skills: ExtractedSkillOut[];
}

export interface CriterionScoreOut {
  key: CriterionKey;
  label: string;
  score: number;
  max_score: number;
  percentage: number;
  status: ScoreBand;
  matched_signals: string[];
  missing_signals: string[];
  explanation: string;
}

export interface ScoringSuggestionOut {
  rule_id: string;
  criterion_key: CriterionKey;
  priority: SuggestionPriority;
  potential_gain: number;
  message: string;
}

export interface ExtractedSectionsMetadataOut {
  detected_sections: string[];
  missing_sections: string[];
  word_count: number;
  bullet_count: number;
  action_verb_count: number;
  quantified_metric_count: number;
  has_email: boolean;
  has_phone: boolean;
  has_technical_links: boolean;
  technical_link_types: string[];
}

export interface ResumeScoreResponse {
  analysis_id: string;
  resume_id: string;
  overall_score: number;
  max_score: number;
  score_band: ScoreBand;
  data_source: string;
  rubric_version: string;
  disclaimer: string;
  coverage_gaps_note: string;
  persisted_skill_count: number;
  criteria: CriterionScoreOut[];
  extracted_sections: ExtractedSectionsMetadataOut;
  strengths: string[];
  weaknesses: string[];
  missing_information: string[];
  heuristic_coverage_gaps: string[];
  suggestions: ScoringSuggestionOut[];
  created_at: string;
}

export interface ResumeAnalysisSummaryOut {
  analysis_id: string;
  resume_id: string;
  overall_score: number;
  max_score: number;
  score_band: ScoreBand;
  data_source: string;
  rubric_version: string;
  persisted_skill_count: number;
  created_at: string;
}

export interface ResumeAnalysisListResponse {
  resume_id: string;
  items: ResumeAnalysisSummaryOut[];
  total: number;
}

export interface ApiErrorPayload {
  detail?: string;
  code?: string;
}

export type PipelineStepStatus = 'pending' | 'running' | 'completed' | 'failed';

export interface PipelineStepState {
  key: 'upload' | 'extract' | 'extract_skills' | 'score';
  label: string;
  status: PipelineStepStatus;
  detail: string;
}
