// shortcut: one French dictionary, no library; switch to i18next when Arabic (RTL) and English arrive
const fr = {
  appName: 'Rukhsaty',
  'login.title': 'Connexion',
  'login.subtitle': 'Congés, missions et notes de frais',
  'login.email': 'Adresse e-mail',
  'login.password': 'Mot de passe',
  'login.submit': 'Se connecter',
  'login.submitting': 'Connexion…',
  'profile.title': 'Mon profil',
  'profile.email': 'E-mail',
  'profile.department': 'Département',
  'profile.manager': 'Responsable',
  'profile.roles': 'Rôles',
  'profile.none': 'Aucun',
  'profile.loading': 'Chargement…',
  'profile.logout': 'Se déconnecter',
  'role.employee': 'Salarié',
  'role.manager': 'Responsable',
  'role.hr': 'RH',
  'role.finance': 'Finance',
  'role.admin': 'Administrateur',
  'error.invalid_credentials': 'Adresse e-mail ou mot de passe incorrect.',
  'error.account_inactive': 'Ce compte est désactivé. Contactez votre service RH.',
  'error.too_many_attempts': 'Trop de tentatives. Réessayez dans quelques minutes.',
  'error.profile_not_found': 'Aucun profil salarié n’est lié à ce compte.',
  'error.unknown': 'Le service est indisponible. Réessayez plus tard.',
} as const

export type MessageKey = keyof typeof fr

export function t(key: MessageKey): string {
  return fr[key]
}

/** Message for a stable API error code (see app/core/errors.py), with a generic fallback. */
export function errorMessage(code: string | undefined): string {
  const key = `error.${code}`
  return key in fr ? fr[key as MessageKey] : fr['error.unknown']
}
