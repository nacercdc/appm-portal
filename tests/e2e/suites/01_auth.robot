*** Settings ***
Documentation     Authentication flows — ADL-027, NFR-SEC-001
Resource          ../keywords/appm_keywords.robot
Resource          ../resources/test_data.robot
Suite Setup       Open APPM Browser
Suite Teardown    Close APPM Browser

*** Test Cases ***

APPM Admin Can Login To Back Office
    [Tags]    auth    smoke    sprint1
    Log In As APPM User    ${APPM_ADMIN_USER}    ${APPM_ADMIN_PASS}
    Title Should Be         APPM Administration | Site administration
    Log Out

MS Admin Can Login To Portal
    [Tags]    auth    smoke    sprint1
    Log In As MS User    ${MS_ADMIN_USER}    ${MS_ADMIN_PASS}
    Title Should Be      APPM Portal | Site administration
    Log Out

Invalid Credentials Show Error
    [Tags]    auth    security    sprint1
    Go To    ${ADMIN_URL}/login/
    Wait Until Element Is Visible    id:id_username
    Input Text     id:id_username    wrong_user
    Input Text     id:id_password    wrong_pass
    Click Button   xpath://input[@type='submit']
    Page Should Contain    Please enter the correct username and password

APPM Portal Not Accessible At Admin URL
    [Tags]    auth    security    isolation    sprint1
    Log In As MS User    ${MS_ADMIN_USER}    ${MS_ADMIN_PASS}
    Go To    ${ADMIN_URL}/members/memberstate/
    Page Should Not Contain    Add member state
    Log Out

APPM Staff Not Accessible At Portal URL
    [Tags]    auth    security    isolation    sprint1
    Log In As APPM User    ${APPM_CS_USER}    ${APPM_CS_PASS}
    Go To    ${PORTAL_BASE_URL}/members/memberstate/
    # APPM staff should see no data in portal (queryset returns none)
    Page Should Not Contain    Add member state
    Log Out
