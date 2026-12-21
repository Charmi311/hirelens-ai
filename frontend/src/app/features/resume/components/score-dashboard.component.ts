import { CommonModule, DatePipe, DecimalPipe } from '@angular/common';
import { Component, computed, input } from '@angular/core';
import { LucideCircleCheck, LucideInfo } from '@lucide/angular';
import {
  ExtractedSkillOut,
  ResumeScoreResponse,
  ScoreBand,
  SuggestionPriority,
} from '../../../core/models/resume.models';

@Component({
  selector: 'app-score-dashboard',
  standalone: true,
  imports: [CommonModule, DatePipe, DecimalPipe, LucideCircleCheck, LucideInfo],
  template: `
    @let report = analysis();
    <div class="space-y-6">
      <!-- Overall Score Banner -->
      <section class="bg-white border border-[#E5E7EB] rounded-lg p-6">
        <div class="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
          <div class="space-y-1">
            <div class="flex flex-wrap items-center gap-2">
              <span class="text-xs font-medium uppercase tracking-wider text-[#6B7280]">
                Deterministic Resume Rubric Score
              </span>
              <span
                class="inline-flex items-center px-2 py-0.5 rounded border text-[11px] font-medium"
                [class]="bandBadgeClass(report.score_band)"
              >
                {{ formatScoreBand(report.score_band) }}
              </span>
              <span
                class="inline-flex items-center px-2 py-0.5 rounded border border-[#E5E7EB] bg-[#F9FAFB] text-[11px] font-medium text-[#374151]"
              >
                {{ report.rubric_version }} · {{ report.data_source }}
              </span>
            </div>
            <div class="flex items-baseline gap-2 pt-1">
              <span class="text-3xl font-semibold tracking-tight text-[#111827] tabular-nums">
                {{ report.overall_score | number: '1.0-2' }}
              </span>
              <span class="text-sm text-[#6B7280] tabular-nums">
                / {{ report.max_score | number: '1.0-0' }}
              </span>
            </div>
            <p class="text-xs text-[#6B7280]">
              Evaluated {{ report.persisted_skill_count }} canonical skill(s) from resume text ·
              Generated {{ report.created_at | date: 'medium' }}
            </p>
          </div>

          <div class="w-full lg:w-64 space-y-1.5">
            <div class="flex justify-between text-xs text-[#6B7280]">
              <span>Rubric alignment</span>
              <span class="tabular-nums font-medium text-[#111827]">
                {{ report.overall_score | number: '1.0-1' }}%
              </span>
            </div>
            <div class="h-2 w-full rounded-full bg-[#F3F4F6] overflow-hidden">
              <div
                class="h-full rounded-full transition-all duration-200"
                [class]="bandBarClass(report.score_band)"
                [style.width.%]="clampPercent(report.overall_score)"
              ></div>
            </div>
          </div>
        </div>

        <!-- Fairness & Non-Probability Disclaimer -->
        <div
          class="mt-4 rounded-md border border-[#E0E7FF] bg-[#EEF2FF]/60 px-3.5 py-2.5 flex items-start gap-2.5"
        >
          <svg lucideInfo [size]="15" class="text-[#4F46E5] mt-0.5 shrink-0"></svg>
          <div class="text-xs text-[#374151] leading-relaxed space-y-1">
            <p>{{ report.disclaimer }}</p>
            <p class="text-[#4B5563]">
              This rule-based score reflects resume structure and text coverage only. It does not
              predict hiring probability, establish technical proficiency, or measure candidate
              potential.
            </p>
          </div>
        </div>
      </section>

      <!-- Structural Document Summary -->
      <section class="grid grid-cols-2 sm:grid-cols-4 gap-3">
        <div class="bg-white border border-[#E5E7EB] rounded-lg p-4">
          <p class="text-[11px] font-medium uppercase tracking-wider text-[#6B7280]">Word count</p>
          <p class="mt-1 text-lg font-semibold text-[#111827] tabular-nums">
            {{ report.extracted_sections.word_count }}
          </p>
        </div>
        <div class="bg-white border border-[#E5E7EB] rounded-lg p-4">
          <p class="text-[11px] font-medium uppercase tracking-wider text-[#6B7280]">Bullets</p>
          <p class="mt-1 text-lg font-semibold text-[#111827] tabular-nums">
            {{ report.extracted_sections.bullet_count }}
          </p>
        </div>
        <div class="bg-white border border-[#E5E7EB] rounded-lg p-4">
          <p class="text-[11px] font-medium uppercase tracking-wider text-[#6B7280]">Action verbs</p>
          <p class="mt-1 text-lg font-semibold text-[#111827] tabular-nums">
            {{ report.extracted_sections.action_verb_count }}
          </p>
        </div>
        <div class="bg-white border border-[#E5E7EB] rounded-lg p-4">
          <p class="text-[11px] font-medium uppercase tracking-wider text-[#6B7280]">
            Impact metrics
          </p>
          <p class="mt-1 text-lg font-semibold text-[#111827] tabular-nums">
            {{ report.extracted_sections.quantified_metric_count }}
          </p>
        </div>
      </section>

      <!-- 7 Scoring Criteria Breakdown -->
      <section class="bg-white border border-[#E5E7EB] rounded-lg">
        <div class="px-5 py-4 border-b border-[#E5E7EB] flex items-center justify-between">
          <div>
            <h2 class="text-sm font-semibold text-[#111827]">Seven-Criterion Score Breakdown</h2>
            <p class="text-xs text-[#6B7280]">
              Every point is traced to signals detected in your resume text and persisted skills.
            </p>
          </div>
          <span class="text-xs font-medium text-[#6B7280] tabular-nums">
            {{ report.criteria.length }} criteria · Max 100
          </span>
        </div>

        <div class="divide-y divide-[#E5E7EB]">
          @for (criterion of report.criteria; track criterion.key) {
            <div class="p-5 space-y-3">
              <div class="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
                <div class="flex items-center gap-2 flex-wrap">
                  <h3 class="text-sm font-medium text-[#111827]">{{ criterion.label }}</h3>
                  <span
                    class="inline-flex items-center px-2 py-0.5 rounded border text-[11px] font-medium"
                    [class]="bandBadgeClass(criterion.status)"
                  >
                    {{ formatScoreBand(criterion.status) }}
                  </span>
                </div>
                <div class="text-xs font-semibold text-[#111827] tabular-nums">
                  {{ criterion.score | number: '1.0-2' }} / {{ criterion.max_score | number: '1.0-0' }}
                  <span class="font-normal text-[#6B7280] ml-1">
                    ({{ criterion.percentage | number: '1.0-1' }}%)
                  </span>
                </div>
              </div>

              <div class="h-1.5 w-full rounded-full bg-[#F3F4F6] overflow-hidden">
                <div
                  class="h-full rounded-full transition-all duration-200"
                  [class]="bandBarClass(criterion.status)"
                  [style.width.%]="clampPercent(criterion.percentage)"
                ></div>
              </div>

              <p class="text-xs text-[#4B5563]">{{ criterion.explanation }}</p>

              <div class="grid grid-cols-1 md:grid-cols-2 gap-3 pt-1">
                <div class="rounded-md border border-[#E5E7EB] bg-[#F9FAFB] p-3">
                  <p class="text-[11px] font-medium uppercase tracking-wider text-[#059669] mb-1.5">
                    Matched Signals ({{ criterion.matched_signals.length }})
                  </p>
                  @if (criterion.matched_signals.length > 0) {
                    <ul class="space-y-1 text-xs text-[#374151]">
                      @for (sig of criterion.matched_signals; track sig) {
                        <li class="flex items-start gap-1.5">
                          <svg
                            lucideCircleCheck
                            [size]="13"
                            class="text-[#059669] mt-0.5 shrink-0"
                          ></svg>
                          <span>{{ sig }}</span>
                        </li>
                      }
                    </ul>
                  } @else {
                    <p class="text-xs text-[#6B7280]">No signals detected for this criterion.</p>
                  }
                </div>

                <div class="rounded-md border border-[#E5E7EB] bg-[#F9FAFB] p-3">
                  <p class="text-[11px] font-medium uppercase tracking-wider text-[#6B7280] mb-1.5">
                    Missing Signals ({{ criterion.missing_signals.length }})
                  </p>
                  @if (criterion.missing_signals.length > 0) {
                    <ul class="space-y-1 text-xs text-[#4B5563] list-disc list-inside">
                      @for (sig of criterion.missing_signals; track sig) {
                        <li>{{ sig }}</li>
                      }
                    </ul>
                  } @else {
                    <p class="text-xs text-[#059669]">All rubric checks for this criterion passed.</p>
                  }
                </div>
              </div>
            </div>
          }
        </div>
      </section>

      <!-- Strengths & Weaknesses -->
      <section class="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div class="bg-white border border-[#E5E7EB] rounded-lg p-5">
          <h2 class="text-sm font-semibold text-[#111827] mb-3">
            Strengths ({{ report.strengths.length }})
          </h2>
          @if (report.strengths.length > 0) {
            <ul class="space-y-2 text-xs text-[#374151]">
              @for (item of report.strengths; track item) {
                <li class="flex items-start gap-2">
                  <svg lucideCircleCheck [size]="14" class="text-[#059669] mt-0.5 shrink-0"></svg>
                  <span>{{ item }}</span>
                </li>
              }
            </ul>
          } @else {
            <p class="text-xs text-[#6B7280]">
              No criteria have reached the Strong (&gt;=70%) threshold yet.
            </p>
          }
        </div>

        <div class="bg-white border border-[#E5E7EB] rounded-lg p-5">
          <h2 class="text-sm font-semibold text-[#111827] mb-3">
            Areas Needing Attention ({{ report.weaknesses.length }})
          </h2>
          @if (report.weaknesses.length > 0) {
            <ul class="space-y-2 text-xs text-[#374151] list-disc list-inside">
              @for (item of report.weaknesses; track item) {
                <li>{{ item }}</li>
              }
            </ul>
          } @else {
            <p class="text-xs text-[#059669]">
              No criteria fell into the Needs Improvement (&lt;40%) band.
            </p>
          }
        </div>
      </section>

      <!-- Missing Resume Information vs Heuristic Placement-Rubric Coverage Gaps -->
      <section class="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div class="bg-white border border-[#E5E7EB] rounded-lg p-5">
          <h2 class="text-sm font-semibold text-[#111827]">
            Missing Resume Information ({{ report.missing_information.length }})
          </h2>
          <p class="mt-0.5 text-xs text-[#6B7280] mb-3">
            Structural document elements or contact items not detected in extracted text.
          </p>
          @if (report.missing_information.length > 0) {
            <ul class="space-y-1.5 text-xs text-[#374151] list-disc list-inside">
              @for (info of report.missing_information; track info) {
                <li>{{ info }}</li>
              }
            </ul>
          } @else {
            <p class="text-xs text-[#059669]">
              All tracked structural sections and contact items were detected.
            </p>
          }
        </div>

        <div class="bg-white border border-[#E5E7EB] rounded-lg p-5">
          <h2 class="text-sm font-semibold text-[#111827]">
            Heuristic Placement-Rubric Coverage Gaps ({{ report.heuristic_coverage_gaps.length }})
          </h2>
          <p class="mt-0.5 text-xs text-[#6B7280] mb-3">
            {{ report.coverage_gaps_note }}
          </p>
          @if (report.heuristic_coverage_gaps.length > 0) {
            <div class="flex flex-wrap gap-2">
              @for (gap of report.heuristic_coverage_gaps; track gap) {
                <span
                  class="inline-flex items-center px-2.5 py-1 rounded-md border border-[#FDE68A] bg-[#FFFBEB] text-xs font-medium text-[#92400E]"
                >
                  {{ gap }}
                </span>
              }
            </div>
          } @else {
            <p class="text-xs text-[#059669]">
              All baseline placement taxonomy categories had at least one matched skill in resume
              text.
            </p>
          }
        </div>
      </section>

      <!-- Actionable Suggestions -->
      <section class="bg-white border border-[#E5E7EB] rounded-lg">
        <div class="px-5 py-4 border-b border-[#E5E7EB]">
          <h2 class="text-sm font-semibold text-[#111827]">
            Actionable Improvement Suggestions ({{ report.suggestions.length }})
          </h2>
          <p class="text-xs text-[#6B7280]">
            Prioritized by maximum recoverable rubric points.
          </p>
        </div>

        @if (report.suggestions.length > 0) {
          <div class="divide-y divide-[#E5E7EB]">
            @for (suggestion of report.suggestions; track suggestion.rule_id + '-' + $index) {
              <div class="px-5 py-3.5 flex flex-col sm:flex-row sm:items-start justify-between gap-2">
                <div class="space-y-1">
                  <div class="flex flex-wrap items-center gap-2">
                    <span
                      class="inline-flex items-center px-2 py-0.5 rounded border text-[11px] font-medium uppercase"
                      [class]="priorityBadgeClass(suggestion.priority)"
                    >
                      {{ suggestion.priority }}
                    </span>
                    <span class="text-[11px] font-medium text-[#6B7280]">
                      {{ suggestion.criterion_key }} · {{ suggestion.rule_id }}
                    </span>
                  </div>
                  <p class="text-xs text-[#111827] leading-relaxed">{{ suggestion.message }}</p>
                </div>
                <span
                  class="shrink-0 inline-flex items-center px-2 py-0.5 rounded border border-[#E0E7FF] bg-[#EEF2FF] text-xs font-medium text-[#4F46E5] tabular-nums"
                >
                  +{{ suggestion.potential_gain | number: '1.0-1' }} pts
                </span>
              </div>
            }
          </div>
        } @else {
          <div class="p-5 text-xs text-[#059669]">
            No remaining rubric improvement suggestions for this resume.
          </div>
        }
      </section>

      <!-- Detected Canonical Skills Grouped by Category -->
      <section class="bg-white border border-[#E5E7EB] rounded-lg p-5">
        <div class="flex items-center justify-between mb-3">
          <div>
            <h2 class="text-sm font-semibold text-[#111827]">
              Detected Canonical Skills ({{ skills().length }})
            </h2>
            <p class="text-xs text-[#6B7280]">
              Normalized skills extracted from resume text (mentions do not verify proficiency).
            </p>
          </div>
        </div>

        @if (groupedSkills().length > 0) {
          <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
            @for (group of groupedSkills(); track group.category) {
              <div class="rounded-md border border-[#E5E7EB] bg-[#F9FAFB] p-3">
                <p class="text-xs font-semibold text-[#111827] mb-2">
                  {{ group.category }} ({{ group.items.length }})
                </p>
                <div class="flex flex-wrap gap-1.5">
                  @for (skill of group.items; track skill.skill_id) {
                    <span
                      class="inline-flex items-center px-2 py-0.5 rounded border border-[#E5E7EB] bg-white text-xs text-[#111827]"
                      [title]="skill.explanation"
                    >
                      {{ skill.name }}
                    </span>
                  }
                </div>
              </div>
            }
          </div>
        } @else {
          <p class="text-xs text-[#6B7280]">
            No persisted canonical skills were detected for this resume.
          </p>
        }
      </section>
    </div>
  `,
})
export class ScoreDashboardComponent {
  readonly analysis = input.required<ResumeScoreResponse>();
  readonly skills = input<ExtractedSkillOut[]>([]);

  readonly groupedSkills = computed(() => {
    const map = new Map<string, ExtractedSkillOut[]>();
    for (const item of this.skills()) {
      const existing = map.get(item.category);
      if (existing) {
        existing.push(item);
      } else {
        map.set(item.category, [item]);
      }
    }
    return Array.from(map.entries()).map(([category, items]) => ({ category, items }));
  });

  formatScoreBand(band: ScoreBand): string {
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

  bandBarClass(band: ScoreBand): string {
    if (band === 'strong') return 'bg-[#059669]';
    if (band === 'developing') return 'bg-[#D97706]';
    return 'bg-[#DC2626]';
  }

  priorityBadgeClass(priority: SuggestionPriority): string {
    if (priority === 'high') {
      return 'border-[#FECACA] bg-[#FEF2F2] text-[#DC2626]';
    }
    if (priority === 'medium') {
      return 'border-[#FDE68A] bg-[#FFFBEB] text-[#B45309]';
    }
    return 'border-[#E5E7EB] bg-[#F9FAFB] text-[#4B5563]';
  }

  clampPercent(value: number): number {
    return Math.min(100, Math.max(0, value));
  }
}
