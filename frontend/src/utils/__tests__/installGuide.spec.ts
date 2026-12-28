import { describe, expect, it } from 'vitest'
import { afterInstall, detectInstallTarget, installSteps } from '../installGuide'

const SAFARI = 'AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.0'
const agents: [string, string, number, string, string][] = [
  ['iPhone Safari', `Mozilla/5.0 (iPhone; CPU iPhone OS 18_7 like Mac OS X) ${SAFARI} Mobile/15E148 Safari/604.1`, 5, 'ios', 'safari'],
  ['iPhone Chrome', 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_7 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) CriOS/140.0 Mobile/15E148 Safari/604.1', 5, 'ios', 'other'],
  ['iPad Safari', `Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) ${SAFARI} Safari/605.1.15`, 5, 'ios', 'safari'],
  ['Mac Safari', `Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) ${SAFARI} Safari/605.1.15`, 0, 'desktop', 'safari'],
  ['Windows Edge', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36 Edg/140.0.0.0', 10, 'desktop', 'other'],
  ['Windows Firefox', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:143.0) Gecko/20100101 Firefox/143.0', 0, 'desktop', 'firefox'],
  ['Samsung Internet', 'Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) SamsungBrowser/28.0 Chrome/130.0.0.0 Mobile Safari/537.36', 5, 'android', 'other'],
]

describe('install guide', () => {
  it.each(agents)('recognises %s', (_name, userAgent, maxTouchPoints, device, browser) => {
    expect(detectInstallTarget({ userAgent, maxTouchPoints })).toEqual({ device, browser })
  })

  it('names the menu entry of the device', () => {
    expect(installSteps({ device: 'ios', browser: 'safari' }).join()).toContain('Zum Home-Bildschirm')
    expect(installSteps({ device: 'desktop', browser: 'safari' }).join()).toContain('Zum Dock hinzufügen')
    expect(installSteps({ device: 'desktop', browser: 'firefox' }).join()).toContain('Chrome oder Edge')
  })

  it('promises Android a dot, not a number', () => {
    expect(afterInstall('android')).toContain('einen Punkt')
    expect(afterInstall('ios')).toContain('wie viele')
  })
})
