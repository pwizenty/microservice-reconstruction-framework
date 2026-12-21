import de.fhdo.lemma.servicedsl.diagram.ServiceGraph;
import de.fhdo.lemma.servicedsl.diagram.ServiceModelReader;
import de.fhdo.lemma.operationdsl.diagram.OperationGraph;
import de.fhdo.lemma.operationdsl.diagram.OperationModelReader;
import de.fhdo.lemma.servicedsl.smells.AuthorizationResult;
import de.fhdo.lemma.servicedsl.smells.CentralizedAuthorizationDetector;
import de.fhdo.lemma.servicedsl.smells.refactoring.*;

import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;
import java.util.stream.*;

/** Headless stand-in for the §3.10 quickfix: detect, build the system's request if any, propose, record, apply.
 *  args: models sourceRoot recordRoot plugin cli model */
public class E2eAuthorizationProposer {
    public static void main(String[] args) throws Exception {
        Path models = Paths.get(args[0]);
        String sourceRoot = args[1];
        Path recordRoot = Paths.get(args[2]);
        Path plugin = Paths.get(args[3]);
        String cli = args[4];
        String model = args[5];

        List<Path> serviceModels;
        try (Stream<Path> s = Files.walk(models)) {
            serviceModels = s.filter(p -> p.toString().endsWith(".services")).sorted().collect(Collectors.toList());
        }
        List<Path> operationModels;
        try (Stream<Path> s = Files.walk(models)) {
            operationModels = s.filter(p -> p.toString().endsWith(".operation")).sorted().collect(Collectors.toList());
        }
        ServiceGraph graph = new ServiceModelReader().read(serviceModels);
        OperationGraph deployment = operationModels.isEmpty() ? null : new OperationModelReader().read(operationModels);
        AuthorizationResult result = new CentralizedAuthorizationDetector().detect(graph, deployment);
        System.out.println("VERDICT " + result.outcomeWord() + " edges=" + result.getEdges() + " checking=" + result.getChecking()
            + " trusting=" + result.getTrusting() + " unexamined=" + result.getUnexamined()
            + (result.getVerdict() == null ? "" : " reason=" + result.getVerdict().getReason()));
        List<RefactoringRequest> requests = RefactoringRequests.ofAuthorization(result, sourceRoot,
            "lemma-smell-refactoring:resolve-centralized-authorization");
        if (requests.isEmpty()) {
            System.out.println("NO_REQUEST the system's authorization is " + result.outcomeWord() + "; nothing to resolve");
            System.exit(3);
        }
        RefactoringRequest request = requests.get(0);
        request.setCliCommand(cli);
        request.setBase(ProposalApplier.headOf(sourceRoot));
        System.out.println("REQUEST " + request.getRootCauseId() + " trusting=" + request.getAuthorization().get(0).getTrusting() + " base=" + request.getBase());
        Proposal proposal = new ClaudeCliProposer(model, plugin, 45).propose(request);
        String skillText = new String(Files.readAllBytes(
            plugin.resolve("skills").resolve("resolve-centralized-authorization").resolve("SKILL.md")), StandardCharsets.UTF_8);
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
        if (refusal != null) { System.out.println("APPLY_REFUSED " + refusal); System.exit(5); }
        ProposalApplier.Outcome outcome = ProposalApplier.apply(recorded, sourceRoot, null, true, null);
        System.out.println("APPLY " + String.join("; ", outcome.done) + (outcome.failure == null ? "" : " FAILURE " + outcome.failure));
        if (!outcome.isSuccess()) System.exit(6);
        System.out.println("COMMIT " + ProposalApplier.headOf(sourceRoot));
    }
}
