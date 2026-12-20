import { useEffect } from 'react'
import { motion, useReducedMotion } from 'framer-motion'
import './IntroAnimation.css'

export const INTRO_STORAGE_KEY = 'ws_intro_played_v3'
const TOTAL_DURATION_MS = 4500

export default function IntroAnimation({ onComplete }) {
  const reduceMotion = useReducedMotion()

  useEffect(() => {
    const duration = reduceMotion ? 900 : TOTAL_DURATION_MS
    const timer = setTimeout(() => {
      try {
        if (typeof sessionStorage !== 'undefined') {
          sessionStorage.setItem(INTRO_STORAGE_KEY, '1')
        }
      } catch {
        // Ignore storage errors
      }
      onComplete?.()
    }, duration)
    return () => clearTimeout(timer)
  }, [onComplete, reduceMotion])

  function handleSkip() {
    try {
      if (typeof sessionStorage !== 'undefined') {
        sessionStorage.setItem(INTRO_STORAGE_KEY, '1')
      }
    } catch {
      // Ignore storage errors
    }
    onComplete?.()
  }

  return (
    <motion.div
      role="dialog"
      aria-label="WinterShield AI introduction"
      data-testid="intro-animation"
      className="ws-intro-overlay"
      initial={{ opacity: 1 }}
      animate={reduceMotion ? { opacity: [1, 1, 0] } : { opacity: [1, 1, 1, 0] }}
      transition={
        reduceMotion
          ? { duration: 0.9, times: [0, 0.72, 1], ease: 'easeOut' }
          : { duration: 4.5, times: [0, 0.84, 0.85, 1], ease: [0.23, 1, 0.32, 1] }
      }
    >
      {/* 0.0–2.7s: Single cinematic modern Indian passenger train emerging & gliding smoothly through winter fog */}
      <motion.div
        className="ws-intro-layer"
        initial={{ opacity: 0.25, scale: 1.14, x: 24 }}
        animate={
          reduceMotion
            ? { opacity: 0.35, scale: 1.0, x: 0 }
            : {
                opacity: [0.25, 0.85, 0.9, 0.22, 0],
                scale: [1.14, 1.07, 1.01, 0.98, 0.97],
                x: [24, 8, -10, -20, -24],
              }
        }
        transition={{ duration: 4.0, times: [0, 0.22, 0.58, 0.72, 1], ease: [0.23, 1, 0.32, 1] }}
      >
        <img
          src="/assets/intro-train-fog.jpg"
          alt=""
          aria-hidden="true"
          className="ws-intro-photo"
        />
      </motion.div>

      {/* Headlight beam illuminating tracks & parting fog */}
      {!reduceMotion && (
        <motion.div
          className="ws-headlight-beam"
          initial={{ opacity: 0, scale: 0.35 }}
          animate={{ opacity: [0, 0.75, 1, 0.35, 0], scale: [0.35, 0.85, 1.4, 1.75, 1.9] }}
          transition={{ duration: 3.1, times: [0, 0.25, 0.55, 0.78, 1], ease: 'easeOut' }}
        />
      )}

      {/* Drifting & parting winter fog layers */}
      {!reduceMotion && (
        <>
          <motion.div
            className="ws-fog-bank"
            initial={{ x: '-10%', opacity: 0.8 }}
            animate={{ x: ['-10%', '6%', '-18%', '-26%'], opacity: [0.8, 0.58, 0.2, 0] }}
            transition={{ duration: 4.3, times: [0, 0.35, 0.72, 1], ease: 'easeOut' }}
          />
          <motion.div
            className="ws-fog-bank ws-fog-bank-secondary"
            initial={{ x: '10%', opacity: 0.68 }}
            animate={{ x: ['10%', '-8%', '18%', '26%'], opacity: [0.68, 0.5, 0.16, 0] }}
            transition={{ duration: 4.3, times: [0, 0.35, 0.72, 1], ease: 'easeOut' }}
          />
        </>
      )}

      <div className="ws-intro-layer ws-intro-vignette" />

      {/* 2.7–3.8s: Large Centered Transparent Logo + Brand Name -> 3.8–4.5s: Homepage transition */}
      <motion.div
        className="relative z-10 flex flex-col items-center justify-center text-center px-6"
        initial={reduceMotion ? { opacity: 1 } : { opacity: 0, scale: 0.92, y: 12 }}
        animate={
          reduceMotion
            ? { opacity: 1 }
            : { opacity: [0, 0, 1, 1, 0], scale: [0.92, 0.92, 1, 1, 1.03], y: [12, 12, 0, 0, -8] }
        }
        transition={
          reduceMotion
            ? { duration: 0.4 }
            : { duration: 4.5, times: [0, 0.56, 0.67, 0.85, 1], ease: [0.23, 1, 0.32, 1] }
        }
      >
        <img
          src="/assets/wintershield-logo.png"
          alt="WinterShield AI logo"
          className="w-36 h-36 sm:w-44 sm:h-44 object-contain drop-shadow-[0_14px_34px_rgba(0,171,228,0.35)]"
        />
        <h1 className="mt-5 display-heading text-3xl sm:text-5xl font-bold tracking-[0.08em] text-white uppercase">
          WINTERSHIELD AI
        </h1>
        <p className="mt-2.5 text-sm sm:text-lg text-sky-100/95 font-medium">
          Predict the Delay. Protect Your Connection. Travel Smarter.
        </p>
      </motion.div>

      <button
        type="button"
        onClick={handleSkip}
        className="absolute bottom-6 right-6 z-20 px-3.5 py-1.5 rounded-full text-xs font-medium text-slate-200 bg-white/10 hover:bg-white/20 border border-white/20 backdrop-blur-md transition-colors cursor-pointer"
      >
        Skip Intro
      </button>
    </motion.div>
  )
}
