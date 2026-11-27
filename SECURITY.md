# Security and data boundaries / Sécurité et données

This local laboratory binds to loopback only. Do not expose Streamlit to public networks or submit real communications, RF captures or personal data. There is no real packet capture, RF transmission or cloud runtime. / Le laboratoire écoute la boucle locale ; ne pas l’exposer publiquement ni lui fournir de communications réelles ou de données personnelles.

The receiver is executed in Bubblewrap with a separate network namespace and explicit filesystem mounts. Generator data, evaluator code and TLS secrets are not mounted. Isolation failure blocks new simulations. It must not be bypassed. The GUI is a laboratory operator/evaluator interface and may show explicitly labeled ground-truth comparisons; it is not the isolated receiver. / L’interface opérateur peut afficher les comparaisons explicitement marquées ; elle n’est pas le récepteur isolé.

Local synthetic TLS sessions generate private material under `.private/`. These are never release inputs or downloadable receiver artifacts. Do not publish new job directories without an independent export audit. Recovered packet captures contain only synthetic traffic; public handshake certificates embedded in TLS records are not private signing keys.

Dependency hashes establish integrity against the pinned set, not absence of vulnerabilities. Third-party package inventories and license evidence are supplied. No vulnerability-contact address or public repository has been invented: report issues privately to the owner through your existing channel until an official disclosure contact is approved.

Windows execution policy, firewall, antivirus and Linux isolation settings are never changed by the launchers. Windows/WSL2 remains NOT_TESTED until tested on actual hardware.
