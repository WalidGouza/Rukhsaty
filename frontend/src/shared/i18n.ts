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
  'nav.home': 'Accueil',
  'nav.leave': 'Mes congés',
  'nav.approvals': 'Approbations',
  'nav.profile': 'Profil',
  'nav.label': 'Navigation principale',
  'leave.title': 'Mes congés',
  'leave.balances': 'Soldes',
  'leave.available': 'disponibles',
  'leave.taken': 'pris',
  'leave.opening': 'Ouverture',
  'leave.accrued': 'Acquis',
  'leave.adjustments': 'Ajustements',
  'leave.approved': 'Pris',
  'leave.pending': 'En attente',
  'leave.entries': 'Détail',
  'leave.noEntries': 'Aucune écriture pour cette période.',
  'leave.new': 'Nouvelle demande',
  'leave.edit': 'Modifier le brouillon',
  'leave.type': 'Type de congé',
  'leave.start': 'Du',
  'leave.end': 'Au',
  'leave.startHalf': 'À partir de l’après-midi',
  'leave.endHalf': 'Jusqu’à midi',
  'leave.reason': 'Motif (facultatif)',
  'leave.preview': 'Durée',
  'leave.saveDraft': 'Enregistrer le brouillon',
  'leave.submit': 'Soumettre',
  'leave.cancelEdit': 'Annuler la modification',
  'leave.requests': 'Mes demandes',
  'leave.noRequests': 'Aucune demande.',
  'leave.allStatuses': 'Tous les statuts',
  'leave.year': 'Année',
  'leave.allYears': 'Toutes les années',
  'leave.status': 'Statut',
  'leave.history': 'Historique',
  'leave.delete': 'Supprimer',
  'leave.modify': 'Modifier',
  'leave.cancel': 'Annuler la demande',
  'leave.decision': 'Décision',
  'leave.saved': 'Brouillon enregistré.',
  'leave.submitted': 'Demande soumise.',
  'leave.cancelled': 'Demande annulée.',
  'leave.deleted': 'Brouillon supprimé.',
  'leave.confirmDelete': 'Supprimer ce brouillon ?',
  'leave.confirmCancel': 'Annuler cette demande ? Les jours reviendront à votre solde.',
  'approvals.confirmHrCancel': 'Annuler ce congé approuvé ? Le salarié récupère ses jours.',
  'status.DRAFT': 'Brouillon',
  'status.SUBMITTED': 'En attente',
  'status.APPROVED': 'Approuvée',
  'status.REJECTED': 'Refusée',
  'status.CANCELLED': 'Annulée',
  'history.submit': 'Soumise',
  'history.approve': 'Approuvée',
  'history.reject': 'Refusée',
  'history.cancel': 'Annulée',
  'history.hr_cancel': 'Annulée par les RH',
  'entry.opening': 'Solde d’ouverture',
  'entry.accrual': 'Acquisition',
  'entry.adjustment': 'Ajustement',
  'entry.carry_over': 'Report',
  'entry.expiry': 'Expiration',
  'approvals.title': 'Approbations',
  'approvals.inbox': 'À traiter',
  'approvals.empty': 'Aucune demande en attente.',
  'approvals.balanceAfter': 'Solde après approbation',
  'approvals.absent': 'Également absents',
  'approvals.comment': 'Commentaire (obligatoire pour refuser)',
  'approvals.approve': 'Approuver',
  'approvals.reject': 'Refuser',
  'approvals.approvedTitle': 'Congés approuvés',
  'approvals.approvedEmpty': 'Aucun congé approuvé cette année.',
  'approvals.hrCancel': 'Annuler (RH)',
  'approvals.hrReason': 'Motif de l’annulation',
  'approvals.done': 'Décision enregistrée.',
  'common.loading': 'Chargement…',
  'home.hello': 'Bonjour',
  'home.period': 'Qui est absent sur la période',
  'home.myTeam': 'Mon équipe',
  'home.myManager': 'Mon responsable',
  'home.colleagues': 'Mes collègues',
  'home.noManager': 'Vous n’avez pas de responsable.',
  'home.noTeam': 'Vous n’avez pas encore d’équipe.',
  'home.reports': 'Mes collaborateurs',
  'home.noReports': 'Personne ne vous est rattaché pour l’instant.',
  'home.pendingOne': 'demande à traiter',
  'home.pendingMany': 'demandes à traiter',
  'home.organization': 'Organisation',
  'home.view': 'Affichage',
  'home.list': 'Par département',
  'home.chart': 'Organigramme',
  'home.awayToday': 'Absents aujourd’hui :',
  'home.nobodyAwayToday': 'personne.',
  'home.noDepartment': 'Sans département',
  'home.search': 'Rechercher un nom',
  'home.allDepartments': 'Tous les départements',
  'home.allManagers': 'Tous les responsables',
  'home.showDeactivated': 'Afficher les comptes désactivés',
  'home.nobodyFound': 'Personne ne correspond à ces filtres.',
  'home.deactivated': 'Désactivé',
  'availability.present': 'Présent',
  'availability.pending': 'En attente',
  'availability.absent': 'Absent',
  'role.employee': 'Salarié',
  'role.manager': 'Responsable',
  'role.hr': 'RH',
  'role.finance': 'Finance',
  'role.admin': 'Administrateur',
  'error.invalid_credentials': 'Adresse e-mail ou mot de passe incorrect.',
  'error.account_inactive': 'Ce compte est désactivé. Contactez votre service RH.',
  'error.too_many_attempts': 'Trop de tentatives. Réessayez dans quelques minutes.',
  'error.profile_not_found': 'Aucun profil salarié n’est lié à ce compte.',
  'error.forbidden': 'Vous n’avez pas les droits pour cette action.',
  'error.invalid_dates': 'Les dates ne sont pas valides.',
  'error.no_working_days': 'Cette période ne contient aucun jour ouvré.',
  'error.half_day_not_allowed': 'Ce type de congé ne permet pas les demi-journées.',
  'error.exceeds_fixed_days': 'La durée dépasse le nombre de jours prévu pour ce congé.',
  'error.start_in_past': 'La date de début est passée.',
  'error.overlap': 'Vous avez déjà une demande sur cette période.',
  'error.insufficient_balance': 'Votre solde est insuffisant pour cette demande.',
  'error.invalid_transition': 'Cette demande a déjà été traitée.',
  'error.not_a_draft': 'Seul un brouillon peut être modifié ou supprimé.',
  'error.self_approval': 'Vous ne pouvez pas traiter votre propre demande.',
  'error.comment_required': 'Un commentaire est obligatoire.',
  'error.already_started': 'Ce congé a déjà commencé : contactez les RH.',
  'error.leave_type_archived': 'Ce type de congé n’est plus proposé.',
  'error.leave_request_not_found': 'Demande introuvable.',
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

const dayFormat = new Intl.NumberFormat('fr-FR', { maximumFractionDigits: 1 })
const dateFormat = new Intl.DateTimeFormat('fr-FR', { day: 'numeric', month: 'short', year: 'numeric' })
const dateTimeFormat = new Intl.DateTimeFormat('fr-FR', { dateStyle: 'medium', timeStyle: 'short' })

/** "1 jour", "2,5 jours" */
export function days(value: number): string {
  return `${dayFormat.format(value)} ${Math.abs(value) > 1 ? 'jours' : 'jour'}`
}

/** An API date (YYYY-MM-DD) read as a local calendar date, never shifted by the timezone. */
export function formatDate(iso: string): string {
  const [y, m, d] = iso.split('-').map(Number)
  return dateFormat.format(new Date(y, m - 1, d))
}

export function formatDateTime(iso: string): string {
  return dateTimeFormat.format(new Date(iso))
}

/** Untyped lookup for keys built at runtime (statuses, roles); falls back to the raw value. */
export function label(prefix: string, value: string): string {
  const key = `${prefix}.${value}`
  return key in fr ? fr[key as MessageKey] : value
}
