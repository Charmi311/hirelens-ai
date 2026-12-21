import { CommonModule, DatePipe } from '@angular/common';
import { HttpEventType, HttpResponse } from '@angular/common/http';
import { Component, DestroyRef, OnInit, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  LucideCircleCheck,
  LucideFileText,
  LucideLoaderCircle,
  LucidePlay,
  LucideRefreshCw,
  LucideUpload,
  LucideX,
} from '@lucide/angular';
import { EMPTY, catchError, filter, finalize, forkJoin, map, of, switchMap, tap } from 'rxjs';
import {
  ExtractedSkillOut,
  PipelineStepState,
  ResumeAnalysisSummaryOut,
  ResumeOut,
  ResumeScoreResponse,
} from '../../core/models/resume.models';
import { MAX_RESUME_SIZE_MB, ResumeService } from '../../core/services/resume.service';
import { AnalysisHistoryComponent } from './components/analysis-history.component';
import { ScoreDashboardComponent } from './components/score-dashboard.component';

function buildInitialSteps(includeUpload: boolean): PipelineStepState[] {
  const steps: PipelineStepState[] = [];
  if (includeUpload) {
    steps.push({
      key: 'upload',
      label: '1. Upload resume',
      status: 'pending',
      detail: 'Validating and storing file',
    });
  }
  steps.push(
    {
      key: 'extract',
      label: includeUpload ? '2. Extract text' : '1. Extract text',
      status: 'pending',
      detail: 'Parsing PDF/DOCX content',
    },
    {
      key: 'extract_skills',
      label: includeUpload ? '3. Extract skills' : '2. Extract skills',
      status: 'pending',
      detail: 'Matching canonical skill taxonomy',
    },
    {
      key: 'score',
      label: includeUpload ? '4. Calculate score' : '3. Calculate score',
      status: 'pending',
      detail: 'Evaluating 7-criterion deterministic rubric',
    },
  );
  return steps;
}

@Component({
  selector: 'app-resume-analyzer',
  standalone: true,
  imports: [
    CommonModule,
    DatePipe,
    LucideUpload,
    LucideFileText,
    LucideCircleCheck,
    LucideLoaderCircle,
    LucidePlay,
    LucideRefreshCw,
    LucideX,
    ScoreDashboardComponent,
    AnalysisHistoryComponent,
  ],
  template: `
    <div class="space-y-6">
      <!-- Page Header -->
      <div class="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 class="text-xl font-semibold text-[#111827] tracking-tight">AI Resume Analyzer</h1>
          <p class="mt-0.5 text-xs text-[#6B7280]">
            Upload a PDF or DOCX resume to extract text, identify canonical skills, and generate an
            explainable deterministic rubric score.
          </p>
        </div>

        @if (selectedResume()) {
          <button
            type="button"
            (click)="runPipelineForSelected()"
            [disabled]="isProcessing() || loadingDetails()"
            class="inline-flex items-center justify-center gap-1.5 px-3.5 py-2 rounded-md bg-[#4F46E5] hover:bg-[#4338CA] disabled:opacity-50 disabled:cursor-not-allowed text-xs font-medium text-white transition-colors"
          >
            <svg lucideRefreshCw [size]="13" [class.animate-spin]="isProcessing()"></svg>
            <span>Re-run Analysis</span>
          </button>
        }
      </div>

      <!-- Global Error Banner -->
      @if (globalError()) {
        <div
          role="alert"
          class="rounded-md border border-[#FECACA] bg-[#FEF2F2] px-4 py-3 text-xs text-[#DC2626] flex items-center justify-between gap-3"
        >
          <span>{{ globalError() }}</span>
          <button
            type="button"
            (click)="globalError.set(null)"
            class="text-[#DC2626] hover:text-[#991B1B]"
            aria-label="Dismiss error"
          >
            <svg lucideX [size]="14"></svg>
          </button>
        </div>
      }

      <!-- Upload & Saved Resumes Row -->
      <div class="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <!-- Upload Card -->
        <section class="lg:col-span-5 bg-white border border-[#E5E7EB] rounded-lg p-5 space-y-4">
          <div class="flex items-center justify-between">
            <h2 class="text-sm font-semibold text-[#111827]">Upload Resume</h2>
            <span class="text-[11px] text-[#6B7280]">PDF or DOCX · Max {{ maxUploadMb }} MB</span>
          </div>

          <label
            for="resume-file-input"
            (dragover)="onDragOver($event)"
            (dragleave)="onDragLeave($event)"
            (drop)="onDrop($event)"
            [class.border-[#4F46E5]]="dragActive()"
            [class.bg-[#EEF2FF]/40]="dragActive()"
            class="block border border-dashed border-[#D1D5DB] hover:border-[#4F46E5] rounded-lg p-5 text-center cursor-pointer transition-colors"
          >
            <input
              id="resume-file-input"
              type="file"
              class="sr-only"
              accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
              [disabled]="isProcessing()"
              (change)="onFileSelected($event)"
            />
            <div class="flex flex-col items-center gap-2">
              <div
                class="w-9 h-9 rounded-full bg-[#EEF2FF] text-[#4F46E5] flex items-center justify-center"
              >
                <svg lucideUpload [size]="16"></svg>
              </div>
              <div>
                <p class="text-xs font-medium text-[#111827]">
                  Click to choose a file or drag and drop
                </p>
                <p class="mt-0.5 text-[11px] text-[#6B7280]">
                  Automatically uploads, extracts text, matches skills, and computes rubric score
                </p>
              </div>
            </div>
          </label>

          @if (validationError()) {
            <div
              role="alert"
              class="rounded-md border border-[#FECACA] bg-[#FEF2F2] px-3 py-2 text-xs text-[#DC2626]"
            >
              {{ validationError() }}
            </div>
          }

          @if (isUploading() || uploadProgress() > 0) {
            <div class="space-y-1.5">
              <div class="flex justify-between text-[11px] text-[#4B5563]">
                <span class="truncate pr-2">{{ pendingFilename() || 'Uploading resume' }}</span>
                <span class="tabular-nums font-medium">{{ uploadProgress() }}%</span>
              </div>
              <div class="h-1.5 w-full rounded-full bg-[#F3F4F6] overflow-hidden">
                <div
                  class="h-full bg-[#4F46E5] transition-all duration-150"
                  [style.width.%]="uploadProgress()"
                ></div>
              </div>
            </div>
          }
        </section>

        <!-- Saved Resumes List -->
        <section class="lg:col-span-7 bg-white border border-[#E5E7EB] rounded-lg p-5 space-y-3">
          <div class="flex items-center justify-between">
            <h2 class="text-sm font-semibold text-[#111827]">
              Uploaded Resumes ({{ resumes().length }})
            </h2>
            @if (loadingResumes()) {
              <span class="inline-flex items-center gap-1.5 text-xs text-[#6B7280]">
                <svg lucideLoaderCircle [size]="13" class="animate-spin"></svg>
                <span>Loading...</span>
              </span>
            }
          </div>

          @if (loadingResumes() && resumes().length === 0) {
            <div class="py-8 text-center text-xs text-[#6B7280]">
              Loading uploaded resumes from your account...
            </div>
          } @else if (resumes().length === 0) {
            <div class="rounded-md border border-[#E5E7EB] bg-[#F9FAFB] p-6 text-center">
              <p class="text-xs font-medium text-[#111827]">No resumes uploaded yet</p>
              <p class="mt-1 text-xs text-[#6B7280]">
                Upload a PDF or DOCX resume on the left to start scoring and tracking your progress.
              </p>
            </div>
          } @else {
            <div class="divide-y divide-[#E5E7EB] border border-[#E5E7EB] rounded-md max-h-56 overflow-y-auto">
              @for (resume of resumes(); track resume.id) {
                <div
                  class="px-3.5 py-2.5 flex items-center justify-between gap-3 transition-colors"
                  [class.bg-[#EEF2FF]/50]="selectedResume()?.id === resume.id"
                >
                  <button
                    type="button"
                    (click)="selectResume(resume)"
                    [disabled]="isProcessing()"
                    class="flex-1 min-w-0 text-left flex items-center gap-2.5 disabled:cursor-not-allowed"
                  >
                    <svg
                      lucideFileText
                      [size]="16"
                      [class.text-[#4F46E5]]="selectedResume()?.id === resume.id"
                      [class.text-[#6B7280]]="selectedResume()?.id !== resume.id"
                      class="shrink-0"
                    ></svg>
                    <div class="min-w-0">
                      <p class="text-xs font-medium text-[#111827] truncate">
                        {{ resume.original_filename }}
                      </p>
                      <p class="text-[11px] text-[#6B7280] tabular-nums">
                        {{ formatFileSize(resume.file_size_bytes) }} · Uploaded
                        {{ resume.uploaded_at | date: 'mediumDate' }}
                      </p>
                    </div>
                  </button>

                  <button
                    type="button"
                    (click)="deleteResume(resume)"
                    [disabled]="isProcessing() || deletingId() === resume.id"
                    class="p-1.5 rounded text-[#6B7280] hover:text-[#DC2626] hover:bg-[#FEF2F2] disabled:opacity-40 transition-colors"
                    [attr.aria-label]="'Delete ' + resume.original_filename"
                  >
                    <svg lucideX [size]="14"></svg>
                  </button>
                </div>
              }
            </div>
          }
        </section>
      </div>

      <!-- Sequential Pipeline Execution Tracker -->
      @if (pipelineSteps().length > 0) {
        <section class="bg-white border border-[#E5E7EB] rounded-lg p-5 space-y-3">
          <div class="flex items-center justify-between">
            <h2 class="text-sm font-semibold text-[#111827]">Processing Pipeline</h2>
            @if (isProcessing()) {
              <span class="text-xs text-[#4F46E5] font-medium">Running sequentially...</span>
            }
          </div>

          <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            @for (step of pipelineSteps(); track step.key) {
              <div
                class="rounded-md border p-3 text-xs space-y-1"
                [class]="stepCardClass(step.status)"
              >
                <div class="flex items-center justify-between gap-2">
                  <span class="font-medium text-[#111827]">{{ step.label }}</span>
                  @if (step.status === 'running') {
                    <svg lucideLoaderCircle [size]="14" class="text-[#4F46E5] animate-spin"></svg>
                  } @else if (step.status === 'completed') {
                    <svg lucideCircleCheck [size]="14" class="text-[#059669]"></svg>
                  } @else if (step.status === 'failed') {
                    <svg lucideX [size]="14" class="text-[#DC2626]"></svg>
                  }
                </div>
                <p class="text-[11px] text-[#4B5563]">{{ step.detail }}</p>
              </div>
            }
          </div>

          @if (pipelineError()) {
            <div
              role="alert"
              class="rounded-md border border-[#FECACA] bg-[#FEF2F2] px-3.5 py-2.5 text-xs text-[#DC2626]"
            >
              {{ pipelineError() }}
            </div>
          }
        </section>
      }

      <!-- Active Analysis Dashboard / Empty / Unavailable States -->
      @if (selectedResume()) {
        @if (loadingDetails()) {
          <div class="bg-white border border-[#E5E7EB] rounded-lg p-8 text-center text-xs text-[#6B7280]">
            Loading scoring analysis and skill breakdown...
          </div>
        } @else if (activeAnalysis(); as report) {
          <app-score-dashboard [analysis]="report" [skills]="skills()"></app-score-dashboard>
        } @else if (analysisUnavailable() && !isProcessing()) {
          <section class="bg-white border border-[#E5E7EB] rounded-lg p-6 text-center space-y-3">
            <p class="text-sm font-medium text-[#111827]">
              No scoring analysis is available yet for {{ selectedResume()!.original_filename }}
            </p>
            <p class="text-xs text-[#6B7280] max-w-lg mx-auto">
              Run text extraction, canonical skill extraction, and deterministic rubric scoring to
              generate your breakdown.
            </p>
            <div>
              <button
                type="button"
                (click)="runPipelineForSelected()"
                class="inline-flex items-center gap-1.5 px-4 py-2 rounded-md bg-[#4F46E5] hover:bg-[#4338CA] text-xs font-medium text-white transition-colors"
              >
                <svg lucidePlay [size]="13"></svg>
                <span>Run Analysis Pipeline</span>
              </button>
            </div>
          </section>
        }

        <app-analysis-history
          [items]="analyses()"
          [activeAnalysisId]="activeAnalysis()?.analysis_id ?? null"
          [loadingLatest]="loadingLatest()"
          (viewLatest)="loadLatestAnalysis()"
        ></app-analysis-history>
      }
    </div>
  `,
})
export class ResumeAnalyzerComponent implements OnInit {
  private readonly resumeService = inject(ResumeService);
  private readonly destroyRef = inject(DestroyRef);

  readonly maxUploadMb = MAX_RESUME_SIZE_MB;

  readonly resumes = signal<ResumeOut[]>([]);
  readonly selectedResume = signal<ResumeOut | null>(null);
  readonly skills = signal<ExtractedSkillOut[]>([]);
  readonly analyses = signal<ResumeAnalysisSummaryOut[]>([]);
  readonly activeAnalysis = signal<ResumeScoreResponse | null>(null);

  readonly loadingResumes = signal<boolean>(false);
  readonly loadingDetails = signal<boolean>(false);
  readonly loadingLatest = signal<boolean>(false);
  readonly isUploading = signal<boolean>(false);
  readonly isProcessing = signal<boolean>(false);
  readonly deletingId = signal<string | null>(null);
  readonly dragActive = signal<boolean>(false);
  readonly analysisUnavailable = signal<boolean>(false);

  readonly uploadProgress = signal<number>(0);
  readonly pendingFilename = signal<string>('');
  readonly validationError = signal<string | null>(null);
  readonly pipelineError = signal<string | null>(null);
  readonly globalError = signal<string | null>(null);
  readonly pipelineSteps = signal<PipelineStepState[]>([]);

  ngOnInit(): void {
    this.loadResumes();
  }

  loadResumes(): void {
    this.loadingResumes.set(true);
    this.globalError.set(null);

    this.resumeService
      .listResumes()
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => this.loadingResumes.set(false)),
      )
      .subscribe({
        next: (res) => {
          this.resumes.set(res.items);
          if (res.items.length > 0 && !this.selectedResume()) {
            this.selectResume(res.items[0]);
          }
        },
        error: (err: unknown) => {
          this.globalError.set(
            this.resumeService.extractErrorMessage(err, 'Failed to load uploaded resumes.'),
          );
        },
      });
  }

  selectResume(resume: ResumeOut): void {
    this.selectedResume.set(resume);
    this.pipelineError.set(null);
    this.globalError.set(null);
    this.analysisUnavailable.set(false);
    this.loadingDetails.set(true);

    forkJoin({
      skills: this.resumeService.getResumeSkills(resume.id).pipe(
        catchError(() => of({ resume_id: resume.id, total_skills: 0, categories_summary: {}, skills: [] })),
      ),
      analyses: this.resumeService.listAnalyses(resume.id).pipe(
        catchError(() => of({ resume_id: resume.id, items: [], total: 0 })),
      ),
      latest: this.resumeService.getLatestAnalysis(resume.id).pipe(
        map((data) => ({ data, unavailable: false })),
        catchError((err: unknown) => {
          const code = this.resumeService.extractErrorCode(err);
          if (code === 'analysis_not_found') {
            return of({ data: null, unavailable: true });
          }
          this.globalError.set(
            this.resumeService.extractErrorMessage(err, 'Failed to load latest analysis.'),
          );
          return of({ data: null, unavailable: true });
        }),
      ),
    })
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => this.loadingDetails.set(false)),
      )
      .subscribe(({ skills, analyses, latest }) => {
        this.skills.set(skills.skills);
        this.analyses.set(analyses.items);
        this.activeAnalysis.set(latest.data);
        this.analysisUnavailable.set(latest.unavailable);
      });
  }

  onDragOver(event: DragEvent): void {
    event.preventDefault();
    if (!this.isProcessing()) {
      this.dragActive.set(true);
    }
  }

  onDragLeave(event: DragEvent): void {
    event.preventDefault();
    this.dragActive.set(false);
  }

  onDrop(event: DragEvent): void {
    event.preventDefault();
    this.dragActive.set(false);
    if (this.isProcessing()) {
      return;
    }
    const file = event.dataTransfer?.files?.item(0) ?? null;
    this.handleSelectedFile(file);
  }

  onFileSelected(event: Event): void {
    const input = event.target as HTMLInputElement;
    const file = input.files?.item(0) ?? null;
    input.value = '';
    this.handleSelectedFile(file);
  }

  handleSelectedFile(file: File | null): void {
    this.validationError.set(null);
    this.pipelineError.set(null);
    this.globalError.set(null);

    if (!file) {
      return;
    }

    const check = this.resumeService.validateResumeFile(file);
    if (!check.valid) {
      this.validationError.set(check.error);
      return;
    }

    this.uploadAndAnalyze(file);
  }

  uploadAndAnalyze(file: File): void {
    this.isProcessing.set(true);
    this.isUploading.set(true);
    this.uploadProgress.set(0);
    this.pendingFilename.set(file.name);
    this.activeAnalysis.set(null);
    this.analysisUnavailable.set(false);
    this.skills.set([]);
    this.analyses.set([]);
    this.pipelineSteps.set(buildInitialSteps(true));
    this.updateStep('upload', 'running', `Uploading ${file.name}...`);

    let uploadedResumeId = '';

    this.resumeService
      .uploadResumeWithProgress(file)
      .pipe(
        tap((event) => {
          if (event.type === HttpEventType.UploadProgress && event.total) {
            const pct = Math.round((event.loaded / event.total) * 100);
            this.uploadProgress.set(pct);
          }
        }),
        filter((event): event is HttpResponse<ResumeOut> => event.type === HttpEventType.Response),
        map((res) => res.body!),
        tap((uploaded) => {
          uploadedResumeId = uploaded.id;
          this.isUploading.set(false);
          this.uploadProgress.set(100);
          this.selectedResume.set(uploaded);
          this.resumes.update((prev) => [uploaded, ...prev.filter((r) => r.id !== uploaded.id)]);
          this.updateStep('upload', 'completed', 'Resume uploaded securely');
        }),
        switchMap((uploaded) => this.executeAnalysisStages(uploaded.id)),
        catchError((err: unknown) => {
          this.isUploading.set(false);
          const failingStep = uploadedResumeId ? this.currentRunningStepKey() : 'upload';
          const msg = this.resumeService.extractErrorMessage(
            err,
            'Resume upload and analysis failed.',
          );
          this.updateStep(failingStep, 'failed', msg);
          this.pipelineError.set(msg);
          return EMPTY;
        }),
        takeUntilDestroyed(this.destroyRef),
        finalize(() => {
          this.isProcessing.set(false);
          this.isUploading.set(false);
        }),
      )
      .subscribe();
  }

  runPipelineForSelected(): void {
    const current = this.selectedResume();
    if (!current || this.isProcessing()) {
      return;
    }

    this.isProcessing.set(true);
    this.pipelineError.set(null);
    this.globalError.set(null);
    this.analysisUnavailable.set(false);
    this.pipelineSteps.set(buildInitialSteps(false));

    this.executeAnalysisStages(current.id)
      .pipe(
        catchError((err: unknown) => {
          const msg = this.resumeService.extractErrorMessage(err, 'Resume analysis failed.');
          this.updateStep(this.currentRunningStepKey(), 'failed', msg);
          this.pipelineError.set(msg);
          return EMPTY;
        }),
        takeUntilDestroyed(this.destroyRef),
        finalize(() => this.isProcessing.set(false)),
      )
      .subscribe();
  }

  loadLatestAnalysis(): void {
    const current = this.selectedResume();
    if (!current || this.loadingLatest()) {
      return;
    }

    this.loadingLatest.set(true);
    this.globalError.set(null);

    this.resumeService
      .getLatestAnalysis(current.id)
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => this.loadingLatest.set(false)),
      )
      .subscribe({
        next: (report) => {
          this.activeAnalysis.set(report);
          this.analysisUnavailable.set(false);
        },
        error: (err: unknown) => {
          if (this.resumeService.extractErrorCode(err) === 'analysis_not_found') {
            this.activeAnalysis.set(null);
            this.analysisUnavailable.set(true);
            return;
          }
          this.globalError.set(
            this.resumeService.extractErrorMessage(err, 'Could not load latest analysis.'),
          );
        },
      });
  }

  deleteResume(resume: ResumeOut): void {
    if (this.isProcessing()) {
      return;
    }

    this.deletingId.set(resume.id);
    this.globalError.set(null);

    this.resumeService
      .deleteResume(resume.id)
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => this.deletingId.set(null)),
      )
      .subscribe({
        next: () => {
          const remaining = this.resumes().filter((item) => item.id !== resume.id);
          this.resumes.set(remaining);
          if (this.selectedResume()?.id === resume.id) {
            this.selectedResume.set(null);
            this.activeAnalysis.set(null);
            this.skills.set([]);
            this.analyses.set([]);
            this.pipelineSteps.set([]);
            this.pipelineError.set(null);
            this.analysisUnavailable.set(false);
            if (remaining.length > 0) {
              this.selectResume(remaining[0]);
            }
          }
        },
        error: (err: unknown) => {
          this.globalError.set(
            this.resumeService.extractErrorMessage(err, 'Failed to delete resume.'),
          );
        },
      });
  }

  formatFileSize(bytes: number): string {
    if (bytes >= 1024 * 1024) {
      return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
    }
    return `${Math.max(1, Math.round(bytes / 1024))} KB`;
  }

  stepCardClass(status: PipelineStepState['status']): string {
    if (status === 'completed') {
      return 'border-[#A7F3D0] bg-[#ECFDF5]/60';
    }
    if (status === 'running') {
      return 'border-[#C7D2FE] bg-[#EEF2FF]/60';
    }
    if (status === 'failed') {
      return 'border-[#FECACA] bg-[#FEF2F2]';
    }
    return 'border-[#E5E7EB] bg-[#F9FAFB]';
  }

  private executeAnalysisStages(resumeId: string) {
    this.updateStep('extract', 'running', 'Extracting text from document...');
    return this.resumeService.extractText(resumeId).pipe(
      switchMap((extractRes) => {
        if (extractRes.extraction_status !== 'extracted') {
          this.updateStep('extract', 'failed', extractRes.message);
          this.pipelineError.set(extractRes.message);
          this.analysisUnavailable.set(true);
          return EMPTY;
        }
        this.updateStep(
          'extract',
          'completed',
          `Extracted ${extractRes.extracted_char_count} characters`,
        );
        this.updateStep('extract_skills', 'running', 'Extracting canonical skills...');
        return this.resumeService.extractSkills(resumeId);
      }),
      tap((skillsRes) => {
        this.skills.set(skillsRes.skills);
        this.updateStep(
          'extract_skills',
          'completed',
          `${skillsRes.total_skills} canonical skill(s) matched`,
        );
        this.updateStep('score', 'running', 'Computing deterministic rubric score...');
      }),
      switchMap(() => this.resumeService.scoreResume(resumeId)),
      tap((scoreRes) => {
        this.activeAnalysis.set(scoreRes);
        this.analysisUnavailable.set(false);
        this.updateStep(
          'score',
          'completed',
          `Score ${scoreRes.overall_score}/${scoreRes.max_score}`,
        );
      }),
      switchMap(() =>
        this.resumeService
          .listAnalyses(resumeId)
          .pipe(catchError(() => of({ resume_id: resumeId, items: [], total: 0 }))),
      ),
      tap((history) => {
        this.analyses.set(history.items);
      }),
    );
  }

  private updateStep(
    key: PipelineStepState['key'],
    status: PipelineStepState['status'],
    detail: string,
  ): void {
    this.pipelineSteps.update((steps) =>
      steps.map((step) => (step.key === key ? { ...step, status, detail } : step)),
    );
  }

  private currentRunningStepKey(): PipelineStepState['key'] {
    const running = this.pipelineSteps().find((s) => s.status === 'running');
    return running?.key ?? 'score';
  }
}
