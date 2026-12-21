import { HttpClient, HttpErrorResponse, HttpEvent } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { environment } from '../../../environments/environment';
import {
  ApiErrorPayload,
  ResumeAnalysisListResponse,
  ResumeDeleteResponse,
  ResumeExtractionResponse,
  ResumeListResponse,
  ResumeOut,
  ResumeScoreResponse,
  ResumeSkillExtractionResponse,
  ResumeSkillListResponse,
} from '../models/resume.models';

export const MAX_RESUME_SIZE_MB = 5;
export const MAX_RESUME_SIZE_BYTES = MAX_RESUME_SIZE_MB * 1024 * 1024;
export const ACCEPTED_RESUME_EXTENSIONS = ['.pdf', '.docx'] as const;
export const ACCEPTED_RESUME_MIME_TYPES = [
  'application/pdf',
  'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
] as const;

export interface FileValidationResult {
  valid: boolean;
  error: string | null;
}

@Injectable({ providedIn: 'root' })
export class ResumeService {
  private readonly http = inject(HttpClient);
  private readonly baseUrl = `${environment.apiUrl}/resumes`;

  validateResumeFile(file: File | null | undefined): FileValidationResult {
    if (!file) {
      return { valid: false, error: 'Please select a PDF or DOCX resume file.' };
    }

    const name = file.name.trim().toLowerCase();
    const hasValidExt = ACCEPTED_RESUME_EXTENSIONS.some((ext) => name.endsWith(ext));
    if (!hasValidExt) {
      return {
        valid: false,
        error: 'Unsupported file format. Only PDF (.pdf) and DOCX (.docx) resumes are allowed.',
      };
    }

    if (file.type && !ACCEPTED_RESUME_MIME_TYPES.includes(file.type as (typeof ACCEPTED_RESUME_MIME_TYPES)[number])) {
      return {
        valid: false,
        error: 'File MIME type does not match a valid PDF or DOCX document.',
      };
    }

    if (file.size <= 0) {
      return { valid: false, error: 'The selected file is empty (0 bytes).' };
    }

    if (file.size > MAX_RESUME_SIZE_BYTES) {
      return {
        valid: false,
        error: `File exceeds the maximum allowed size of ${MAX_RESUME_SIZE_MB} MB.`,
      };
    }

    return { valid: true, error: null };
  }

  uploadResumeWithProgress(file: File): Observable<HttpEvent<ResumeOut>> {
    const formData = new FormData();
    formData.append('file', file, file.name);
    return this.http.post<ResumeOut>(`${this.baseUrl}/upload`, formData, {
      reportProgress: true,
      observe: 'events',
    });
  }

  listResumes(): Observable<ResumeListResponse> {
    return this.http.get<ResumeListResponse>(this.baseUrl);
  }

  deleteResume(resumeId: string): Observable<ResumeDeleteResponse> {
    return this.http.delete<ResumeDeleteResponse>(`${this.baseUrl}/${resumeId}`);
  }

  extractText(resumeId: string): Observable<ResumeExtractionResponse> {
    return this.http.post<ResumeExtractionResponse>(`${this.baseUrl}/${resumeId}/extract`, {});
  }

  extractSkills(resumeId: string): Observable<ResumeSkillExtractionResponse> {
    return this.http.post<ResumeSkillExtractionResponse>(
      `${this.baseUrl}/${resumeId}/extract-skills`,
      {},
    );
  }

  getResumeSkills(resumeId: string): Observable<ResumeSkillListResponse> {
    return this.http.get<ResumeSkillListResponse>(`${this.baseUrl}/${resumeId}/skills`);
  }

  scoreResume(resumeId: string): Observable<ResumeScoreResponse> {
    return this.http.post<ResumeScoreResponse>(`${this.baseUrl}/${resumeId}/score`, {});
  }

  listAnalyses(resumeId: string): Observable<ResumeAnalysisListResponse> {
    return this.http.get<ResumeAnalysisListResponse>(`${this.baseUrl}/${resumeId}/analyses`);
  }

  getLatestAnalysis(resumeId: string): Observable<ResumeScoreResponse> {
    return this.http.get<ResumeScoreResponse>(`${this.baseUrl}/${resumeId}/analyses/latest`);
  }

  extractErrorMessage(err: unknown, fallback: string): string {
    if (err instanceof HttpErrorResponse) {
      const payload = err.error as ApiErrorPayload | null;
      if (payload?.detail) {
        return payload.detail;
      }
      if (err.status === 0) {
        return 'Cannot reach the HireLens API server. Verify the backend is running.';
      }
    }
    return fallback;
  }

  extractErrorCode(err: unknown): string | null {
    if (err instanceof HttpErrorResponse) {
      const payload = err.error as ApiErrorPayload | null;
      return payload?.code ?? null;
    }
    return null;
  }
}
