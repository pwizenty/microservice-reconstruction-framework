import de.fhdo.lemma.servicedsl.diagram.ServiceGraph;
import de.fhdo.lemma.servicedsl.diagram.ServiceModelReader;
import de.fhdo.lemma.servicedsl.smells.AuthenticationResult;
import de.fhdo.lemma.servicedsl.smells.UnauthenticatedTrafficDetector;
import de.fhdo.lemma.servicedsl.smells.refactoring.*;

import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;
import java.util.stream.*;

/** Headless stand-in for the §3.8 quickfix: detect, build the request for one cause, propose, record, apply.
 *  args: models sourceRoot recordRoot causeId plugin cli model */
public class E2eAuthenticationProposer {
    public static void main(String[] args) throws Exception {
        Path models = Paths.get(args[0]);
        String sourceRoot = args[1];
        Path recordRoot = Paths.get(args[2]);
        String causeId = args[3];
        Path plugin = Paths.get(args[4]);
        String cli = args[5];
        String model = args[6];

        List<Path> serviceModels;
        try (Stream<Path> s = Files.walk(models)) {
            serviceModels = s.filter(p -> p.toString().endsWith(".services")).sorted().collect(Collectors.toList());
        }
        ServiceGraph graph = new ServiceModelReader().read(serviceModels);
        AuthenticationResult result = new UnauthenticatedTrafficDetector().detect(graph);
        List<RefactoringRequest> requests = RefactoringRequests.ofAuthentication(result, sourceRoot,
            "lemma-smell-refactoring:resolve-unauthenticated-traffic");
        RefactoringRequest request = requests.stream().filter(r -> causeId.equals(r.getRootCauseId())).findFirst().orElse(null);
        if (request == null) {
            System.out.println("NO_REQUEST for " + causeId + "; causes present: "
                + requests.stream().map(RefactoringRequest::getRootCauseId).collect(Collectors.joining(", ")));
            System.exit(3);
        }
        request.setCliCommand(cli);
        request.setBase(ProposalApplier.headOf(sourceRoot));
        System.out.println("REQUEST " + request.getRootCauseId() + " findings=" + request.findingCount()
            + " missingHalf=" + request.getAuthentication().get(0).getMissingHalf() + " base=" + request.getBase());

        Proposal proposal = new ClaudeCliProposer(model, plugin, 45).propose(request);
        String skillText = new String(Files.readAllBytes(
            plugin.resolve("skills").resolve("resolve-unauthenticated-traffic").resolve("SKILL.md")), StandardCharsets.UTF_8);
        Path folder = ProposalRecord.write(recordRoot, request, proposal, skillText);
        System.out.println("RECORD " + folder);
        if (proposal.getFailure() != null && !proposal.getFailure().isEmpty()) {
            System.out.println("PROPOSAL_FAILED " + proposal.getFailure());
            System.exit(4);
        }
        System.out.println("PATCH_LINES " + proposal.getPatch().split("\n").length);

        RecordedProposal recorded = RecordedProposal.at(folder);
        String refusal = ProposalApplication.refusal(recorded, ProposalApplier.headOf(sourceRoot),
            ProposalApplier.applies(sourceRoot, recorded.getPatch()));
        if (refusal != null) {
            System.out.println("APPLY_REFUSED " + refusal);
            System.exit(5);
        }
        ProposalApplier.Outcome outcome = ProposalApplier.apply(recorded, sourceRoot, null, true, null);
        System.out.println("APPLY " + String.join("; ", outcome.done)
            + (outcome.failure == null ? "" : " FAILURE " + outcome.failure));
        if (!outcome.isSuccess()) System.exit(6);
        System.out.println("COMMIT " + ProposalApplier.headOf(sourceRoot));
    }
}
