import { handleApiRequest, type Env } from './api';

export default {
  fetch(request: Request, env: Env): Promise<Response> {
    const { pathname } = new URL(request.url);
    if (pathname === '/api' || pathname.startsWith('/api/')) {
      return handleApiRequest(request, env);
    }

    // Matched static files and SPA navigation are served directly by Workers
    // Static Assets. This fallback is for paths deliberately sent to the script.
    return Promise.resolve(new Response('Not found', { status: 404 }));
  },
} satisfies ExportedHandler<Env>;
