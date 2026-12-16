Use the skill lemma-smell-refactoring:resolve-insufficient-access-control.

## Finding

Security smell: Insufficient access control (Ponce et al. (2022), §3.1).

12 operation(s) of **PolicyManagement** may be invoked by
anyone who reaches the service, and share one cause:
**the access control of PolicyManagement**. Resolve the cause, which means its
filter chain closes every operation below that is not named as one to
stay open, and states the ones that are as declared exceptions.

## The facts, as the reconstructed LEMMA service model states them

**InsuranceQuoteRequestProcessingResource.getInsuranceQuoteRequests** (GET `/insurance-quote-requests`)
Judged: the service's filter chain declares no authorization, so every request is permitted
@javaWithSpring::_aspects.SecurityFilterChain(authorization = "none", csrfDisabled = true, methodSecurity = true)

**InsuranceQuoteRequestProcessingResource.getInsuranceQuoteRequest** (GET `/insurance-quote-requests/{id}`)
Judged: the service's filter chain declares no authorization, so every request is permitted
@javaWithSpring::_aspects.SecurityFilterChain(authorization = "none", csrfDisabled = true, methodSecurity = true)

**InsuranceQuoteRequestProcessingResource.respondToInsuranceQuoteRequest** (PATCH `/insurance-quote-requests/{id}`)
Judged: the service's filter chain declares no authorization, so every request is permitted
@javaWithSpring::_aspects.SecurityFilterChain(authorization = "none", csrfDisabled = true, methodSecurity = true)

**RiskComputationService.computeRiskFactor** (POST `/riskfactor/compute`)
Judged: the service's filter chain declares no authorization, so every request is permitted
@javaWithSpring::_aspects.SecurityFilterChain(authorization = "none", csrfDisabled = true, methodSecurity = true)

**CustomerInformationHolder.getCustomers** (GET `/customers`)
Judged: the service's filter chain declares no authorization, so every request is permitted
@javaWithSpring::_aspects.SecurityFilterChain(authorization = "none", csrfDisabled = true, methodSecurity = true)

**CustomerInformationHolder.getCustomer** (GET `/customers/{customerIdDto}`)
Judged: the service's filter chain declares no authorization, so every request is permitted
@javaWithSpring::_aspects.SecurityFilterChain(authorization = "none", csrfDisabled = true, methodSecurity = true)

**CustomerInformationHolder.getPolicies** (GET `/customers/{customerIdDto}/policies`)
Judged: the service's filter chain declares no authorization, so every request is permitted
@javaWithSpring::_aspects.SecurityFilterChain(authorization = "none", csrfDisabled = true, methodSecurity = true)

**PolicyInformationHolder.createPolicy** (POST `/policies`)
Judged: the service's filter chain declares no authorization, so every request is permitted
@javaWithSpring::_aspects.SecurityFilterChain(authorization = "none", csrfDisabled = true, methodSecurity = true)

**PolicyInformationHolder.updatePolicy** (PUT `/policies/{policyId}`)
Judged: the service's filter chain declares no authorization, so every request is permitted
@javaWithSpring::_aspects.SecurityFilterChain(authorization = "none", csrfDisabled = true, methodSecurity = true)

**PolicyInformationHolder.deletePolicy** (DELETE `/policies/{policyId}`)
Judged: the service's filter chain declares no authorization, so every request is permitted
@javaWithSpring::_aspects.SecurityFilterChain(authorization = "none", csrfDisabled = true, methodSecurity = true)

**PolicyInformationHolder.getPolicies** (GET `/policies`)
Judged: the service's filter chain declares no authorization, so every request is permitted
@javaWithSpring::_aspects.SecurityFilterChain(authorization = "none", csrfDisabled = true, methodSecurity = true)

**PolicyInformationHolder.getPolicy** (GET `/policies/{policyId}`)
Judged: the service's filter chain declares no authorization, so every request is permitted
@javaWithSpring::_aspects.SecurityFilterChain(authorization = "none", csrfDisabled = true, methodSecurity = true)

The models carry no file paths by design. Locate the service's security
configuration class and the controllers of the operations yourself.

## To stay open

None. Close every operation above.

## Scope

This cause only: the access control of PolicyManagement.

Do NOT touch the following, which are separate causes handled by their
own proposals:
- the access control of CustomerManagement

## Done when

- the service's SecurityFilterChain reconstructs with
  authorization = "configured", not "unresolved"
- every operation above that is not named as to stay open matches an
  AccessRule granting authenticated, hasRole or hasAuthority, or
  carries a PreAuthorize with method security enabled
- every operation named as to stay open matches an AccessRule with
  permitAll and declaredOpen = true, and no other operation does
- every affected service still compiles
- the test suite still passes on a clean checkout of your patch
- the system starts, a request to a closed operation without a
  credential is refused, and a request to a declared exception still
  answers as before

The literature's refactoring for this smell is: Use OAuth 2.0.
