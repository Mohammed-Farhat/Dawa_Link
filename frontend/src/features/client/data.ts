import { useQuery } from '@tanstack/react-query'

import { api, unwrap } from '../../api/client'

// What several screens of the client's portal read from the API.

export function usePublicConfig() {
  return useQuery({
    queryKey: ['config'],
    queryFn: () => unwrap(api.GET('/api/v1/config/public')),
    staleTime: 5 * 60_000,
  })
}

export function useDistricts() {
  return useQuery({
    queryKey: ['districts'],
    queryFn: () => unwrap(api.GET('/api/v1/districts')),
    staleTime: Infinity,
  })
}

/** How often a reservation still to pick up is read again while its page is open: the
 * pharmacy presses [Picked up] or [Not available] on its own screen, and the client's
 * must follow without a reload. Only while the page is visible (TanStack's default). */
const WAITING_REFRESH_MS = 10_000
/** The same for the list of reservations to pick up (Home, My medicines). */
const ACTIVE_REFRESH_MS = 30_000

export function useReservations(view: 'active' | 'history') {
  return useQuery({
    queryKey: ['reservations', view],
    queryFn: () => unwrap(api.GET('/api/v1/reservations', { params: { query: { view } } })),
    refetchInterval: view === 'active' ? ACTIVE_REFRESH_MS : false,
  })
}

export function useReservation(id: string) {
  return useQuery({
    queryKey: ['reservation', id],
    queryFn: () =>
      unwrap(
        api.GET('/api/v1/reservations/{reservation_id}', {
          params: { path: { reservation_id: id } },
        }),
      ),
    retry: false,
    // A ticket open at the counter: once the pharmacist presses [Picked up], it says so
    // (it used to stay "Show this at the counter", with [Cancel this reservation]).
    refetchInterval: (query) => (query.state.data?.state === 'RESERVED' ? WAITING_REFRESH_MS : false),
  })
}

/** The offers waiting for the client's tap. Asked again often: an offer lasts two hours. */
export function useOffers() {
  return useQuery({
    queryKey: ['offers'],
    queryFn: () => unwrap(api.GET('/api/v1/offers')),
    refetchInterval: 10_000,
  })
}

export function useRequests(state: 'open' | 'closed') {
  return useQuery({
    queryKey: ['requests', state],
    queryFn: () => unwrap(api.GET('/api/v1/requests', { params: { query: { state } } })),
    refetchInterval: state === 'open' ? 10_000 : false,
  })
}

/** What the client watches for right now ([Notify me]). */
export function useWatches() {
  return useQuery({
    queryKey: ['watches'],
    queryFn: () => unwrap(api.GET('/api/v1/watches', { params: { query: { state: 'live' } } })),
    refetchInterval: 30_000,
  })
}
