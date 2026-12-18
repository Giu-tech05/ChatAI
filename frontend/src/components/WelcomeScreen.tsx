type WelcomeScreenProps = {
  isCreating: boolean
  onCreate: () => void
}

export function WelcomeScreen({
  isCreating,
  onCreate,
}: WelcomeScreenProps) {
  return (
    <section className="welcome-view">
      <div className="welcome-icon" aria-hidden="true">
        <span />
        <span />
        <span />
      </div>
      <p className="eyebrow">IDEE, PROGETTI, CONVERSAZIONI</p>
      <h1>Uno spazio per pensare insieme.</h1>
      <p className="welcome-copy">
        Crea una conversazione, fai una domanda e continua il dialogo con
        l’assistente AI.
      </p>
      <button
        className="primary-button"
        type="button"
        onClick={onCreate}
        disabled={isCreating}
      >
        <span aria-hidden="true">＋</span>
        {isCreating ? 'Creazione...' : 'Inizia una conversazione'}
      </button>
    </section>
  )
}
