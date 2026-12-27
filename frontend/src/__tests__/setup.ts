import { beforeEach } from 'vitest'
import { clearResponseCache } from '@/utils/responseCache'

// Answers kept for the next visit would otherwise leak from one test into the next.
beforeEach(clearResponseCache)
