import { useCallback, useEffect, useState } from 'react'

type BeforeInstallPromptEvent = Event & {
  prompt: () => Promise<void>
  userChoice: Promise<{ outcome: 'accepted' | 'dismissed'; platform: string }>
}

const DISMISS_KEY = 'edumind:install-dismissed-at'
const DISMISS_DAYS = 14

export const isStandalone = () =>
  (typeof window !== 'undefined' && window.matchMedia?.('(display-mode: standalone)').matches) ||
  (typeof navigator !== 'undefined' && (navigator as any).standalone === true)

export const isIos = () =>
  typeof navigator !== 'undefined' &&
  (/iphone|ipad|ipod/i.test(navigator.userAgent) ||
    (navigator.platform === 'MacIntel' && (navigator as any).maxTouchPoints > 1))

/** Captures the browser's install prompt so the app can offer it from its own UI. */
export function useInstall() {
  const [deferred, setDeferred] = useState<BeforeInstallPromptEvent | null>(null)
  const [installed, setInstalled] = useState(isStandalone)

  useEffect(() => {
    const onPrompt = (e: Event) => { e.preventDefault(); setDeferred(e as BeforeInstallPromptEvent) }
    const onInstalled = () => { setInstalled(true); setDeferred(null) }
    window.addEventListener('beforeinstallprompt', onPrompt)
    window.addEventListener('appinstalled', onInstalled)
    return () => {
      window.removeEventListener('beforeinstallprompt', onPrompt)
      window.removeEventListener('appinstalled', onInstalled)
    }
  }, [])

  const install = useCallback(async () => {
    if (!deferred) return false
    await deferred.prompt()
    const choice = await deferred.userChoice
    setDeferred(null)
    return choice.outcome === 'accepted'
  }, [deferred])

  return { canInstall: !!deferred, installed, install }
}

const dismissedRecently = () => {
  const raw = Number(localStorage.getItem(DISMISS_KEY) || 0)
  return raw > 0 && Date.now() - raw < DISMISS_DAYS * 864e5
}

const IOS_STEPS = 'Tap Share in Safari, then "Add to Home Screen".'

/** Small install card, shown on phones until the app is installed or dismissed. */
export function InstallBanner({ raised = false }: { raised?: boolean }) {
  const { canInstall, installed, install } = useInstall()
  const [hidden, setHidden] = useState(dismissedRecently)
  const [showIos, setShowIos] = useState(false)
  const ios = isIos()
  if (installed || hidden || (!canInstall && !ios)) return null

  const dismiss = () => { localStorage.setItem(DISMISS_KEY, String(Date.now())); setHidden(true) }

  return (
    <div className={`fixed inset-x-3 z-40 rounded-xl border border-slate-200 bg-white p-3 shadow-lg dark:border-slate-700 dark:bg-slate-900 md:inset-x-auto md:right-4 md:w-80 ${raised ? 'bottom-[calc(5rem+env(safe-area-inset-bottom,0px))] md:bottom-4' : 'bottom-4'}`}>
      <div className="flex items-start gap-3">
        <img src="/icons/icon-192.png" alt="" width={40} height={40} className="h-10 w-10 shrink-0 rounded-lg" />
        <div className="min-w-0 flex-1">
          <p className="text-sm font-semibold">Install EduMind</p>
          <p className="text-xs text-slate-500 dark:text-slate-400">Home screen icon, full screen, opens without the browser bar.</p>
          {showIos && <p className="mt-1 text-xs text-brand-600 dark:text-indigo-300">{IOS_STEPS}</p>}
          <div className="mt-2 flex flex-wrap gap-2">
            {canInstall
              ? <button className="btn-primary px-3 py-1.5 text-xs" onClick={() => void install()}>Install</button>
              : <button className="btn-primary px-3 py-1.5 text-xs" onClick={() => setShowIos((v) => !v)}>How to install</button>}
            <button className="btn-ghost px-3 py-1.5 text-xs" onClick={dismiss}>Not now</button>
          </div>
        </div>
      </div>
    </div>
  )
}

/** Row for the app's "More" sheet. */
export function InstallRow() {
  const { canInstall, installed, install } = useInstall()
  const [showIos, setShowIos] = useState(false)
  if (installed) return <p className="text-xs text-slate-500 dark:text-slate-400">Installed as an app on this device.</p>
  if (canInstall) return <button className="btn-ghost w-full" onClick={() => void install()}>Install app</button>
  if (isIos()) return (
    <div className="rounded-lg border border-slate-200 p-3 text-xs text-slate-600 dark:border-slate-700 dark:text-slate-300">
      <button className="font-medium text-brand-600 dark:text-indigo-300" onClick={() => setShowIos((v) => !v)}>Add to Home Screen</button>
      {showIos && <p className="mt-1">{IOS_STEPS}</p>}
    </div>
  )
  return null
}
