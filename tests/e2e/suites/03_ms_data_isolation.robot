*** Settings ***
Documentation     Critical: MS data isolation across all portal views (TD-007).
...               A user from MS-Kenya must never see MS-Nigeria data.
Resource          ../keywords/appm_keywords.robot
Resource          ../resources/test_data.robot
Suite Setup       Open APPM Browser
Suite Teardown    Close APPM Browser

*** Test Cases ***

Nigeria Procurement User Cannot See Kenya Inquiries
    [Tags]    isolation    critical    security    sprint3
    Log In As MS User    ${MS_PROC_NG_USER}    ${MS_PROC_NG_PASS}
    Go To Portal Module   inquiries    inquiry
    Page Should Not Contain    Kenya

Kenya Finance User Cannot See Nigeria Funding
    [Tags]    isolation    critical    security    sprint4
    Log In As MS User    ${MS_FINANCE_USER}    ${MS_FINANCE_PASS}
    Go To Portal Module   funding    fundingaccount
    Page Should Not Contain    Nigeria

Accessing Another MS Order Via URL Manipulation Is Blocked
    [Tags]    isolation    critical    security    sprint5
    # Attempt direct URL access to object belonging to another MS
    Log In As MS User    ${MS_PROC_NG_USER}    ${MS_PROC_NG_PASS}
    # Kenya order PK=1 — Nigeria user should get a 403 or empty page
    Go To    ${PORTAL_BASE_URL}/orders/order/1/change/
    Run Keyword And Continue On Failure
    ...    Page Should Not Contain    Kenya
