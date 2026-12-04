# Procédure : escalade d'un incident de sécurité

## Niveaux du SOC
- N1 (analyste) : tri des alertes, qualification, premières actions de confinement prévues dans les playbooks.
- N2 (analyste senior) : investigation approfondie, analyse des journaux et de la mémoire, décisions d'isolement.
- N3 / CERT : réponse à incident majeure, forensique, coordination avec la direction.

## Quand escalader
Un analyste N1 escalade au N2 lorsque :
- une compromission de compte ou de poste est confirmée ou fortement suspectée ;
- l'incident touche un serveur critique (Active Directory, base de données de production, messagerie) ;
- l'alerte n'est couverte par aucun playbook ;
- le traitement dépasse 30 minutes sans qualification claire.

## Délais de prise en charge (SLA)
- Criticité HAUTE : prise en charge en 15 minutes, escalade immédiate au N2 et appel de l'astreinte.
- Criticité MOYENNE : prise en charge en 1 heure.
- Criticité BASSE : prise en charge en 8 heures ouvrées.

## Contenu du ticket d'escalade
Le ticket doit contenir : l'identifiant de l'alerte, les horodatages en UTC, les machines et comptes concernés, les IOC (IP, domaines, hash), les actions déjà réalisées et la criticité proposée.

## Fuite de données personnelles
Si des données personnelles sont touchées, prévenir le DPO sans délai : le RGPD impose une notification à l'autorité de contrôle dans les 72 heures après la prise de connaissance de la violation.
