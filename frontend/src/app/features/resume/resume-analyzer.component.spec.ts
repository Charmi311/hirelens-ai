import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { environment } from '../../../environments/environment';
import {
  ResumeAnalysisListResponse,
  ResumeExtractionResponse,
  ResumeOut,
  ResumeScoreResponse,
  ResumeSkillExtractionResponse,
} from '../../core/models/resume.models';
import { ResumeAnalyzerComponent } from './resume-analyzer.component';

const MOCK_RESUME: ResumeOut = {
  id: 'resume-100',
  original_filename: 'charmi_resume.pdf',
  mime_type: 'application/pdf',
  file_size_bytes: 184320,
  content_hash: 'sha256-hash',
  uploaded_at: '2026-12-21T09:00:00Z',
};

const MOCK_SCORE_RESPONSE: ResumeScoreResponse = {
  analysis_id: 'analysis-2',
  resume_id: 'resume-100',
  overall_score: 78.5,
  max_score: 100.0,
  score_band: 'strong',
  data_source: 'rule_based',
  rubric_version: 'rubric_v1',
  disclaimer:
    "This score measures alignment with HireLens AI's deterministic placement-resume rubric. It is not a hiring probability.",
  coverage_gaps_note:
    'Heuristic placement-rubric coverage gaps indicate baseline taxonomy categories with no detected matches in the uploaded resume text.',
  persisted_skill_count: 9,
  criteria: [
    {
      key: 'structure',
      label: 'Structure and Contact Completeness',
      score: 15,
      max_score: 15,
      percentage: 100,
      status: 'strong',
      matched_signals: ['Email address detected (+3.0)', 'Phone number detected (+2.0)'],
      missing_signals: [],
      explanation: 'Detected 4 of 4 core sections and 420 words.',
    },
    {
      key: 'skills',
      label: 'Technical Skills Breadth and Stack Coverage',
      score: 22,
      max_score: 25,
      percentage: 88,
      status: 'strong',
      matched_signals: ['9 persisted canonical skills matched (+12.0)'],
      missing_signals: ['8-12 skills matched; 13+ yields full breadth tier (12.0/15.0)'],
      explanation: 'Evaluated 9 persisted canonical skill(s) across 4 categories.',
    },
    {
      key: 'projects',
      label: 'Projects and Technical Implementation',
      score: 18,
      max_score: 20,
      percentage: 90,
      status: 'strong',
      matched_signals: ['3 project entries detected (+8.0)'],
      missing_signals: [],
      explanation: 'Detected Projects section with 3 entry/entries.',
    },
    {
      key: 'experience',
      label: 'Work Experience and Internships',
      score: 0,
      max_score: 15,
      percentage: 0,
      status: 'needs_improvement',
      matched_signals: [],
      missing_signals: ['Work experience or internship section not detected (0/15.0)'],
      explanation: 'No Work Experience section detected; scored 0/15 without judging potential.',
    },
    {
      key: 'education',
      label: 'Education and Academic Details',
      score: 10,
      max_score: 10,
      percentage: 100,
      status: 'strong',
      matched_signals: ['Education section detected (+3.0)'],
      missing_signals: [],
      explanation: 'Evaluated Education section presence and degree details.',
    },
    {
      key: 'certifications',
      label: 'Certifications and Achievements',
      score: 5,
      max_score: 5,
      percentage: 100,
      status: 'strong',
      matched_signals: ['2 certification/achievement entries detected (+3.0)'],
      missing_signals: [],
      explanation: 'Detected Certifications section with 2 entries.',
    },
    {
      key: 'content_quality',
      label: 'Content Quality and Quantified Impact',
      score: 8.5,
      max_score: 10,
      percentage: 85,
      status: 'strong',
      matched_signals: ['6 distinct engineering action verbs used (+4.0)'],
      missing_signals: [],
      explanation: 'Detected 8 bullets and 3 metrics.',
    },
  ],
  extracted_sections: {
    detected_sections: ['skills', 'projects', 'education', 'certifications'],
    missing_sections: ['experience'],
    word_count: 420,
    bullet_count: 8,
    action_verb_count: 6,
    quantified_metric_count: 3,
    has_email: true,
    has_phone: true,
    has_technical_links: true,
    technical_link_types: ['github', 'linkedin'],
  },
  strengths: ['Projects and Technical Implementation: 18.0/20.0'],
  weaknesses: ['Work Experience and Internships: 0.0/15.0'],
  missing_information: ['Work experience or internship section'],
  heuristic_coverage_gaps: ['Cloud and DevOps'],
  suggestions: [
    {
      rule_id: 'experience_missing_section',
      criterion_key: 'experience',
      priority: 'high',
      potential_gain: 15,
      message: 'Students can strengthen readiness through relevant projects or internships.',
    },
  ],
  created_at: '2026-12-21T10:15:00Z',
};

const MOCK_HISTORY: ResumeAnalysisListResponse = {
  resume_id: 'resume-100',
  items: [
    {
      analysis_id: 'analysis-2',
      resume_id: 'resume-100',
      overall_score: 78.5,
      max_score: 100,
      score_band: 'strong',
      data_source: 'rule_based',
      rubric_version: 'rubric_v1',
      persisted_skill_count: 9,
      created_at: '2026-12-21T10:15:00Z',
    },
    {
      analysis_id: 'analysis-1',
      resume_id: 'resume-100',
      overall_score: 62,
      max_score: 100,
      score_band: 'developing',
      data_source: 'rule_based',
      rubric_version: 'rubric_v1',
      persisted_skill_count: 5,
      created_at: '2026-12-20T08:00:00Z',
    },
  ],
  total: 2,
};

describe('ResumeAnalyzerComponent', () => {
  let httpMock: HttpTestingController;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [ResumeAnalyzerComponent],
      providers: [provideHttpClient(), provideHttpClientTesting()],
    }).compileComponents();

    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpMock.verify();
  });

  function initWithEmptyResumes() {
    const fixture = TestBed.createComponent(ResumeAnalyzerComponent);
    fixture.detectChanges();

    expect(fixture.nativeElement.textContent).toContain('Loading uploaded resumes');
    const listReq = httpMock.expectOne(`${environment.apiUrl}/resumes`);
    listReq.flush({ items: [], total: 0 });
    fixture.detectChanges();
    return fixture;
  }

  it('should display empty state when no resumes exist and reject invalid files client-side', () => {
    const fixture = initWithEmptyResumes();
    const el = fixture.nativeElement as HTMLElement;
    expect(el.textContent).toContain('No resumes uploaded yet');

    const badFile = new File(['bad'], 'resume.txt', { type: 'text/plain' });
    fixture.componentInstance.handleSelectedFile(badFile);
    fixture.detectChanges();

    expect(el.textContent).toContain('Unsupported file format');
    httpMock.expectNone(`${environment.apiUrl}/resumes/upload`);
  });

  it('should run upload -> extract -> extract-skills -> score sequentially and render full dashboard + history', () => {
    const fixture = initWithEmptyResumes();
    const validFile = new File(['%PDF-1.4 resume'], 'charmi_resume.pdf', {
      type: 'application/pdf',
    });

    fixture.componentInstance.handleSelectedFile(validFile);
    fixture.detectChanges();
    expect(fixture.componentInstance.isProcessing()).toBe(true);
    expect(fixture.nativeElement.textContent).toContain('Running sequentially');

    // Step 1: Upload
    const upReq = httpMock.expectOne(`${environment.apiUrl}/resumes/upload`);
    expect(upReq.request.method).toBe('POST');
    httpMock.expectNone(`${environment.apiUrl}/resumes/resume-100/extract`);
    upReq.flush(MOCK_RESUME);

    // Step 2: Extract text
    const extReq = httpMock.expectOne(`${environment.apiUrl}/resumes/resume-100/extract`);
    expect(extReq.request.method).toBe('POST');
    httpMock.expectNone(`${environment.apiUrl}/resumes/resume-100/extract-skills`);
    const extBody: ResumeExtractionResponse = {
      resume_id: 'resume-100',
      extraction_status: 'extracted',
      extracted_char_count: 1450,
      extracted_at: '2026-12-21T10:00:00Z',
      message: 'Text extracted.',
    };
    extReq.flush(extBody);

    // Step 3: Extract skills (must happen before scoring)
    const skillsReq = httpMock.expectOne(
      `${environment.apiUrl}/resumes/resume-100/extract-skills`,
    );
    expect(skillsReq.request.method).toBe('POST');
    httpMock.expectNone(`${environment.apiUrl}/resumes/resume-100/score`);
    const skillsBody: ResumeSkillExtractionResponse = {
      resume_id: 'resume-100',
      total_skills: 1,
      categories_summary: { 'Programming Languages': 1 },
      skills: [
        {
          skill_id: 1,
          name: 'Python',
          normalized_name: 'python',
          category: 'Programming Languages',
          confidence_score: 0.9,
          match_method: 'exact',
          matched_terms: ['Python'],
          explanation: 'Matched in Skills section',
          extracted_at: '2026-12-21T10:01:00Z',
        },
      ],
      extracted_at: '2026-12-21T10:01:00Z',
    };
    skillsReq.flush(skillsBody);

    // Step 4: Score
    const scoreReq = httpMock.expectOne(`${environment.apiUrl}/resumes/resume-100/score`);
    expect(scoreReq.request.method).toBe('POST');
    scoreReq.flush(MOCK_SCORE_RESPONSE);

    // History reload after score
    const histReq = httpMock.expectOne(`${environment.apiUrl}/resumes/resume-100/analyses`);
    histReq.flush(MOCK_HISTORY);

    fixture.detectChanges();
    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';

    expect(fixture.componentInstance.isProcessing()).toBe(false);
    expect(text).toContain('78.5');
    expect(text).toContain('Strong');
    expect(text).toContain('rubric_v1');
    expect(text).toContain('rule_based');
    expect(text).toContain('not a hiring probability');
    expect(text).toContain('Structure and Contact Completeness');
    expect(text).toContain('Technical Skills Breadth and Stack Coverage');
    expect(text).toContain('Projects and Technical Implementation');
    expect(text).toContain('Work Experience and Internships');
    expect(text).toContain('Education and Academic Details');
    expect(text).toContain('Certifications and Achievements');
    expect(text).toContain('Content Quality and Quantified Impact');
    expect(text).toContain('Work experience or internship section');
    expect(text).toContain('Cloud and DevOps');
    expect(text).toContain('+15 pts');
    expect(text).toContain('Python');
    expect(text).toContain('Analysis History (2)');
    expect(text).toContain('62 / 100');
  });

  it('should halt pipeline on ocr_required extraction and surface clear message without calling score', () => {
    const fixture = initWithEmptyResumes();
    const file = new File(['%PDF-1.4 scanned'], 'scan.pdf', { type: 'application/pdf' });

    fixture.componentInstance.handleSelectedFile(file);
    httpMock.expectOne(`${environment.apiUrl}/resumes/upload`).flush(MOCK_RESUME);

    const extReq = httpMock.expectOne(`${environment.apiUrl}/resumes/resume-100/extract`);
    extReq.flush({
      resume_id: 'resume-100',
      extraction_status: 'ocr_required',
      extracted_char_count: 0,
      extracted_at: null,
      message: 'Scanned image-only PDF detected; OCR is not supported yet.',
    });

    httpMock.expectNone(`${environment.apiUrl}/resumes/resume-100/extract-skills`);
    httpMock.expectNone(`${environment.apiUrl}/resumes/resume-100/score`);

    fixture.detectChanges();
    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain('Scanned image-only PDF detected; OCR is not supported yet.');
    expect(fixture.componentInstance.isProcessing()).toBe(false);
  });

  it('should render unavailable-analysis state when latest returns 404 and handle scoring API errors', () => {
    const fixture = TestBed.createComponent(ResumeAnalyzerComponent);
    fixture.detectChanges();

    httpMock
      .expectOne(`${environment.apiUrl}/resumes`)
      .flush({ items: [MOCK_RESUME], total: 1 });

    httpMock
      .expectOne(`${environment.apiUrl}/resumes/resume-100/skills`)
      .flush({ resume_id: 'resume-100', total_skills: 0, categories_summary: {}, skills: [] });

    httpMock
      .expectOne(`${environment.apiUrl}/resumes/resume-100/analyses`)
      .flush({ resume_id: 'resume-100', items: [], total: 0 });

    httpMock.expectOne(`${environment.apiUrl}/resumes/resume-100/analyses/latest`).flush(
      { detail: 'No scoring analysis found for this resume.', code: 'analysis_not_found' },
      { status: 404, statusText: 'Not Found' },
    );

    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('No scoring analysis is available yet');

    // Trigger manual run and simulate failure during scoring
    fixture.componentInstance.runPipelineForSelected();
    httpMock.expectOne(`${environment.apiUrl}/resumes/resume-100/extract`).flush({
      resume_id: 'resume-100',
      extraction_status: 'extracted',
      extracted_char_count: 500,
      extracted_at: '2026-12-21T10:00:00Z',
      message: 'OK',
    });
    httpMock.expectOne(`${environment.apiUrl}/resumes/resume-100/extract-skills`).flush({
      resume_id: 'resume-100',
      total_skills: 0,
      categories_summary: {},
      skills: [],
      extracted_at: '2026-12-21T10:01:00Z',
    });
    httpMock.expectOne(`${environment.apiUrl}/resumes/resume-100/score`).flush(
      { detail: 'Scoring service failed unexpectedly.', code: 'scoring_error' },
      { status: 500, statusText: 'Internal Server Error' },
    );

    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('Scoring service failed unexpectedly.');
    expect(fixture.componentInstance.isProcessing()).toBe(false);
  });

  it('should refresh latest analysis when clicking View Latest Analysis in history', () => {
    const fixture = TestBed.createComponent(ResumeAnalyzerComponent);
    fixture.detectChanges();

    httpMock.expectOne(`${environment.apiUrl}/resumes`).flush({ items: [MOCK_RESUME], total: 1 });
    httpMock
      .expectOne(`${environment.apiUrl}/resumes/resume-100/skills`)
      .flush({ resume_id: 'resume-100', total_skills: 0, categories_summary: {}, skills: [] });
    httpMock.expectOne(`${environment.apiUrl}/resumes/resume-100/analyses`).flush(MOCK_HISTORY);
    httpMock
      .expectOne(`${environment.apiUrl}/resumes/resume-100/analyses/latest`)
      .flush(MOCK_SCORE_RESPONSE);

    fixture.detectChanges();
    const viewLatestBtn = Array.from(
      (fixture.nativeElement as HTMLElement).querySelectorAll('button'),
    ).find((b) => b.textContent?.includes('View Latest Analysis')) as HTMLButtonElement;

    expect(viewLatestBtn).toBeTruthy();
    viewLatestBtn.click();

    const refreshReq = httpMock.expectOne(
      `${environment.apiUrl}/resumes/resume-100/analyses/latest`,
    );
    expect(refreshReq.request.method).toBe('GET');
    refreshReq.flush(MOCK_SCORE_RESPONSE);

    fixture.detectChanges();
    expect(fixture.componentInstance.loadingLatest()).toBe(false);
  });
});
