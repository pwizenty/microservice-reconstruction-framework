Use the skill lemma-smell-refactoring:resolve-insufficient-access-control.

## Finding

Security smell: Insufficient access control (Ponce et al. (2022), §3.1).

6 operation(s) of **CustomerManagement** may be invoked by
anyone who reaches the service, and share one cause:
**the access control of CustomerManagement**. Resolve the cause, which means its
filter chain closes every operation below that is not named as one to
stay open, and states the ones that are as declared exceptions.

## The facts, as the reconstructed LEMMA service model states them

**NotificationInformationHolder.getNotifications** (GET `/notifications`)
Judged: the service's filter chain declares no authorization, so every request is permitted
@javaWithSpring::_aspects.SecurityFilterChain(authorization = "none", csrfDisabled = true, methodSecurity = true)

**InteractionLogInformationHolder.getInteractionLog** (GET `/interaction-logs/{customerId}`)
Judged: the service's filter chain declares no authorization, so every request is permitted
@javaWithSpring::_aspects.SecurityFilterChain(authorization = "none", csrfDisabled = true, methodSecurity = true)

**InteractionLogInformationHolder.acknowledgeInteractions** (PATCH `/interaction-logs/{customerId}`)
Judged: the service's filter chain declares no authorization, so every request is permitted
@javaWithSpring::_aspects.SecurityFilterChain(authorization = "none", csrfDisabled = true, methodSecurity = true)

**CustomerInformationHolder.getCustomers** (GET `/customers`)
Judged: the service's filter chain declares no authorization, so every request is permitted
@javaWithSpring::_aspects.SecurityFilterChain(authorization = "none", csrfDisabled = true, methodSecurity = true)

**CustomerInformationHolder.getCustomer** (GET `/customers/{customerId}`)
Judged: the service's filter chain declares no authorization, so every request is permitted
@javaWithSpring::_aspects.SecurityFilterChain(authorization = "none", csrfDisabled = true, methodSecurity = true)

**CustomerInformationHolder.updateCustomer** (PUT `/customers/{customerId}`)
Judged: the service's filter chain declares no authorization, so every request is permitted
@javaWithSpring::_aspects.SecurityFilterChain(authorization = "none", csrfDisabled = true, methodSecurity = true)

The models carry no file paths by design. Locate the service's security
configuration class and the controllers of the operations yourself.

## To stay open

None. Close every operation above.

## Scope

This cause only: the access control of CustomerManagement.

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
