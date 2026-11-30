import type { Schemas } from '../../../api/client'

/** The reservations a used [Reserve] card made, as the API names them in its `data`. */
export function reservationsMade(card: Schemas['Card']): string[] {
  const made = (card.data as { reservation_ids?: unknown } | undefined)?.reservation_ids
  return Array.isArray(made) ? made.filter((id): id is string => typeof id === 'string') : []
}
