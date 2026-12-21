import { HttpEventType, provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { environment } from '../../../environments/environment';
import { ResumeOut } from '../models/resume.models';
import { MAX_RESUME_SIZE_BYTES, ResumeService } from './resume.service';

describe('ResumeService', () => {
  let service: ResumeService;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    service = TestBed.inject(ResumeService);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpMock.verify();
  });

  it('should validate PDF and DOCX files strictly against backend size and type limits', () => {
    expect(service.validateResumeFile(null).valid).toBe(false);

    const badExt = new File(['hello'], 'notes.txt', { type: 'text/plain' });
    expect(service.validateResumeFile(badExt).error).toContain('PDF (.pdf) and DOCX (.docx)');

    const badMime = new File(['hello'], 'resume.pdf', { type: 'image/png' });
    expect(service.validateResumeFile(badMime).error).toContain('MIME type');

    const emptyPdf = new File([], 'empty.pdf', { type: 'application/pdf' });
    expect(service.validateResumeFile(emptyPdf).error).toContain('empty');

    const oversized = new File([new Uint8Array(MAX_RESUME_SIZE_BYTES + 1)], 'big.pdf', {
      type: 'application/pdf',
    });
    expect(service.validateResumeFile(oversized).error).toContain('5 MB');

    const validPdf = new File(['%PDF-1.4 sample'], 'cv.pdf', { type: 'application/pdf' });
    expect(service.validateResumeFile(validPdf)).toEqual({ valid: true, error: null });

    const validDocx = new File(['PK'], 'cv.docx', {
      type: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    });
    expect(service.validateResumeFile(validDocx)).toEqual({ valid: true, error: null });
  });

  it('should upload to /resumes/upload with multipart FormData and progress events', () => {
    const file = new File(['%PDF-1.4 test'], 'candidate.pdf', { type: 'application/pdf' });
    const events: unknown[] = [];

    service.uploadResumeWithProgress(file).subscribe((event) => events.push(event));

    const req = httpMock.expectOne(`${environment.apiUrl}/resumes/upload`);
    expect(req.request.method).toBe('POST');
    expect(req.request.body instanceof FormData).toBe(true);
    expect(req.request.reportProgress).toBe(true);

    req.event({ type: HttpEventType.UploadProgress, loaded: 5, total: 10 });
    const mockResume: ResumeOut = {
      id: 'res-1',
      original_filename: 'candidate.pdf',
      mime_type: 'application/pdf',
      file_size_bytes: 13,
      content_hash: 'abc123',
      uploaded_at: '2026-12-21T10:00:00Z',
    };
    req.flush(mockResume);

    expect(events.length).toBeGreaterThanOrEqual(2);
  });

  it('should call extract, extract-skills, score, analyses, and latest endpoints with exact paths', () => {
    service.extractText('res-1').subscribe();
    const extReq = httpMock.expectOne(`${environment.apiUrl}/resumes/res-1/extract`);
    expect(extReq.request.method).toBe('POST');
    extReq.flush({});

    service.extractSkills('res-1').subscribe();
    const skillsReq = httpMock.expectOne(`${environment.apiUrl}/resumes/res-1/extract-skills`);
    expect(skillsReq.request.method).toBe('POST');
    skillsReq.flush({});

    service.scoreResume('res-1').subscribe();
    const scoreReq = httpMock.expectOne(`${environment.apiUrl}/resumes/res-1/score`);
    expect(scoreReq.request.method).toBe('POST');
    scoreReq.flush({});

    service.listAnalyses('res-1').subscribe();
    const histReq = httpMock.expectOne(`${environment.apiUrl}/resumes/res-1/analyses`);
    expect(histReq.request.method).toBe('GET');
    histReq.flush({ resume_id: 'res-1', items: [], total: 0 });

    service.getLatestAnalysis('res-1').subscribe();
    const latestReq = httpMock.expectOne(`${environment.apiUrl}/resumes/res-1/analyses/latest`);
    expect(latestReq.request.method).toBe('GET');
    latestReq.flush({});
  });

  it('should extract backend detail error message and error code on failure', () => {
    let capturedMsg = '';
    let capturedCode: string | null = null;

    service.scoreResume('res-1').subscribe({
      error: (err) => {
        capturedMsg = service.extractErrorMessage(err, 'Fallback error');
        capturedCode = service.extractErrorCode(err);
      },
    });

    const req = httpMock.expectOne(`${environment.apiUrl}/resumes/res-1/score`);
    req.flush(
      { detail: 'Resume text has not been extracted yet.', code: 'resume_text_not_extracted' },
      { status: 400, statusText: 'Bad Request' },
    );

    expect(capturedMsg).toBe('Resume text has not been extracted yet.');
    expect(capturedCode).toBe('resume_text_not_extracted');
  });
});
