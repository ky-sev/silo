import { RenderMode, ServerRoute } from '@angular/ssr';

import { SILO_FUNCTIONALITIES } from './core/silo-functionalities';

export const serverRoutes: ServerRoute[] = [
  {
    path: 'functionalities/:id',
    renderMode: RenderMode.Prerender,
    async getPrerenderParams() {
      return SILO_FUNCTIONALITIES.map((item) => ({ id: item.id }));
    },
  },
  {
    path: '**',
    renderMode: RenderMode.Prerender,
  },
];
