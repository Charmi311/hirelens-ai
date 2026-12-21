import { CommonModule, DatePipe, DecimalPipe } from '@angular/common';
import { Component, input, output } from '@angular/core';
import { LucideClock, LucideRefreshCw } from '@lucide/angular';
import { ResumeAnalysisSummaryOut, ScoreBand } from '../../../core/models/resume.models';

@Component({
  selector: 'app-analysis-history',
  standalone: true,
  imports: [CommonModule, DatePipe, DecimalPipe, LucideClock, LucideRefreshCw],
  template: `
    <section class="bg-white border border-[#E5E7EB] rounded-lg">
      <div class="px-5 py-4 border-b border-[#E5E7EB] flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
        <div class="flex items-center gap-2">
          <svg lucideClock [size]="15" class="text-[#6B7280]"></svg>
          <div>
            <h2 class="text-sm font-semibold text-[#111827]">
              Analysis History ({{ items().length }})
            </h2>
            <p class="text-xs text-[#6B7280]">
              Saved deterministic scoring snapshots ordered newest first.
            </p>
          </div>
        </div>

        <button
          type="button"
          (click)="viewLatest.emit()"
          [disabled]="loadingLatest() || items().length === 0"
          class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md border border-[#E5E7EB] bg-white hover:bg-[#F3F4F6] disabled:opacity-50 disabled:cursor-not-allowed text-xs font-medium text-[#111827] transition-colors"
        >
          <svg lucideRefreshCw [size]="13" [class.animate-spin]="loadingLatest()"></svg>
          <span>View Latest Analysis</span>
        </button>
      </div>

      @if (items().length > 0) {
        <div class="overflow-x-auto">
          <table class="w-full text-left border-collapse">
            <thead>
              <tr class="border-b border-[#E5E7EB] bg-[#F9FAFB] text-[11px] font-medium uppercase tracking-wider text-[#6B7280]">
                <th class="px-5 py-2.5">Scored At</th>
                <th class="px-5 py-2.5">Score</th>
                <th class="px-5 py-2.5">Score Band</th>
                <th class="px-5 py-2.5">Skills</th>
                <th class="px-5 py-2.5">Rubric / Source</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-[#E5E7EB] text-xs">
              @for (item of items(); track item.analysis_id; let idx = $index) {
                <tr
                  [class.bg-[#EEF2FF]/40]="item.analysis_id === activeAnalysisId()"
                  class="hover:bg-[#F9FAFB] transition-colors"
                >
                  <td class="px-5 py-3 text-[#111827] whitespace-nowrap">
                    <div class="flex items-center gap-2">
                      <span>{{ item.created_at | date: 'medium' }}</span>
                      @if (idx === 0) {
                        <span
                          class="px-1.5 py-0.5 rounded bg-[#EEF2FF] text-[#4F46E5] text-[10px] font-medium"
                        >
                          Latest
                        </span>
                      }
                    </div>
                  </td>
                  <td class="px-5 py-3 font-semibold text-[#111827] tabular-nums">
                    {{ item.overall_score | number: '1.0-2' }} / {{ item.max_score | number: '1.0-0' }}
                  </td>
                  <td class="px-5 py-3">
                    <span
                      class="inline-flex items-center px-2 py-0.5 rounded border text-[11px] font-medium"
                      [class]="bandBadgeClass(item.score_band)"
                    >
                      {{ formatBand(item.score_band) }}
                    </span>
                  </td>
                  <td class="px-5 py-3 text-[#374151] tabular-nums">
                    {{ item.persisted_skill_count }}
                  </td>
                  <td class="px-5 py-3 text-[#6B7280]">
                    {{ item.rubric_version }} · {{ item.data_source }}
                  </td>
                </tr>
              }
            </tbody>
          </table>
        </div>
      } @else {
        <div class="p-5 text-xs text-[#6B7280]">
          No previous scoring runs saved for this resume yet.
        </div>
      }
    </section>
  `,
})
export class AnalysisHistoryComponent {
  readonly items = input<ResumeAnalysisSummaryOut[]>([]);
  readonly activeAnalysisId = input<string | null>(null);
  readonly loadingLatest = input<boolean>(false);

  readonly viewLatest = output<void>();

  formatBand(band: ScoreBand): string {
    if (band === 'strong') return 'Strong';
    if (band === 'developing') return 'Developing';
    return 'Needs Improvement';
  }

  bandBadgeClass(band: ScoreBand): string {
    if (band === 'strong') {
      return 'border-[#A7F3D0] bg-[#ECFDF5] text-[#059669]';
    }
    if (band === 'developing') {
      return 'border-[#FDE68A] bg-[#FFFBEB] text-[#B45309]';
    }
    return 'border-[#FECACA] bg-[#FEF2F2] text-[#DC2626]';
  }
}
