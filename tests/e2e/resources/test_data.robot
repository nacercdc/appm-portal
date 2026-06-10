*** Variables ***
# Override these with environment variables in CI
${ADMIN_URL}         http://localhost:8000/admin
${PORTAL_BASE_URL}   http://localhost:8000/portal

# APPM test accounts (seeded by management command in test setup)
${APPM_ADMIN_USER}     appm_admin_test
${APPM_ADMIN_PASS}     TestPass123!
${APPM_CS_USER}        appm_cs_test
${APPM_CS_PASS}        TestPass123!

# MS test accounts
${MS_ADMIN_USER}       ms_admin_ke_test
${MS_ADMIN_PASS}       TestPass123!
${MS_PROCURE_USER}     ms_proc_ke_test
${MS_PROCURE_PASS}     TestPass123!
${MS_FINANCE_USER}     ms_fin_ke_test
${MS_FINANCE_PASS}     TestPass123!

# Second MS (for isolation tests)
${MS_PROC_NG_USER}     ms_proc_ng_test
${MS_PROC_NG_PASS}     TestPass123!
