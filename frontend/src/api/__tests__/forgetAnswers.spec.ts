import { AxiosError, type InternalAxiosRequestConfig } from 'axios'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import apiClient from '@/api'
import { clearResponseCache } from '@/utils/responseCache'

vi.mock('@/utils/responseCache', () => ({ clearResponseCache: vi.fn() }))

const answer = (status: number) => (config: InternalAxiosRequestConfig) => {
  const response = { data: {}, status, statusText: '', headers: {}, config }
  return status < 400 ? Promise.resolve(response) : Promise.reject(new AxiosError('refused', undefined, config, null, response))
}

describe('kept list answers and write requests', () => {
  beforeEach(() => vi.mocked(clearResponseCache).mockClear())

  it('survive reading', async () => {
    await apiClient.get('/members/', { adapter: answer(200) })
    await apiClient.post('/emails/recipient_check/', {}, { adapter: answer(200) })
    expect(clearResponseCache).not.toHaveBeenCalled()
  })

  it('are dropped before and after a write, also when the server refuses it', async () => {
    await apiClient.post('/members/', {}, { adapter: answer(201) })
    expect(clearResponseCache).toHaveBeenCalledTimes(2)
    await apiClient.patch('/members/1/', {}, { adapter: answer(409) }).catch(() => undefined)
    expect(clearResponseCache).toHaveBeenCalledTimes(4)
  })
})
