import { Routes } from '@angular/router';
import { authGuard, guestGuard } from './core/guards/auth.guard';
import { LoginComponent } from './features/auth/login.component';
import { RegisterComponent } from './features/auth/register.component';
import { DashboardComponent } from './features/dashboard/dashboard.component';
import { ModulePlaceholderComponent } from './features/modules/module-placeholder.component';
import { ProfileComponent } from './features/profile/profile.component';
import { AppShellComponent } from './shared/components/app-shell.component';

export const routes: Routes = [
  {
    path: 'login',
    component: LoginComponent,
    canActivate: [guestGuard],
  },
  {
    path: 'register',
    component: RegisterComponent,
    canActivate: [guestGuard],
  },
  {
    path: '',
    component: AppShellComponent,
    canActivate: [authGuard],
    children: [
      { path: '', pathMatch: 'full', redirectTo: 'dashboard' },
      { path: 'dashboard', component: DashboardComponent },
      { path: 'profile', component: ProfileComponent },
      {
        path: 'resume',
        component: ModulePlaceholderComponent,
        data: {
          title: 'AI Resume Analyzer',
          phase: 'Phase 3',
          description:
            'PDF/DOCX parsing, NLP skill extraction, explainable scoring rubric, and Gemini critique.',
        },
      },
      {
        path: 'jobs',
        component: ModulePlaceholderComponent,
        data: {
          title: 'Intelligent Job Matching',
          phase: 'Phase 4',
          description:
            'Sentence Transformer semantic embeddings, Scikit-learn job-role classification, and Adzuna job listings.',
        },
      },
      {
        path: 'interview',
        component: ModulePlaceholderComponent,
        data: {
          title: 'AI Mock Interview',
          phase: 'Phase 5',
          description:
            'FAISS RAG interview question generation and structured Gemini answer evaluations.',
        },
      },
      {
        path: 'skills',
        component: ModulePlaceholderComponent,
        data: {
          title: 'Skill Gap & Learning Roadmap',
          phase: 'Phase 6',
          description:
            'Weighted recommendation engine comparing your skills to target role requirements with YouTube resources.',
        },
      },
      {
        path: 'dsa',
        component: ModulePlaceholderComponent,
        data: {
          title: 'DSA Practice',
          phase: 'Phase 6',
          description:
            'Categorized coding challenges executed via isolated Judge0 sandbox integration.',
        },
      },
    ],
  },
  { path: '**', redirectTo: 'dashboard' },
];
