import { type ResolveFn, Routes } from '@angular/router';

import { findFunctionalityById } from './core/silo-functionalities';

const functionalityTitleResolver: ResolveFn<string> = (route) => {
  const item = findFunctionalityById(route.paramMap.get('id'));
  return item ? `${item.title} | Silo` : 'Functionality Not Found | Silo';
};

export const routes: Routes = [
  {
    path: '',
    title: 'Overview | Silo',
    loadComponent: () =>
      import('./features/home/home.page').then((m) => m.HomePage),
  },
  {
    path: 'functionalities',
    title: 'Functionalities | Silo',
    loadComponent: () =>
      import('./features/functionalities/functionalities.page').then(
        (m) => m.FunctionalitiesPage,
      ),
  },
  {
    path: 'functionalities/:id',
    title: functionalityTitleResolver,
    loadComponent: () =>
      import('./features/functionalities/functionality-detail.page').then(
        (m) => m.FunctionalityDetailPage,
      ),
  },
  {
    path: '**',
    redirectTo: '',
  },
];
